import os
import json
from typing import Dict, Any, TypedDict
from langgraph.graph import StateGraph, END
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

from tools import (
    tool_log_interaction,
    tool_edit_interaction,
    tool_search_hcp_history,
    tool_clarify_missing_information,
    tool_recommend_next_action,
    DEFAULT_FORM_DATA
)


# ==========================================
# LangGraph State Schema
# ==========================================
class AgentState(TypedDict):
    user_message: str
    current_form_data: Dict[str, Any]
    selected_tool: str
    reply: str
    extracted_data: Dict[str, Any]
    tool_used: str


# ==========================================
# Node 1: Intent Classification
# ==========================================
def classify_intent_node(state: AgentState) -> Dict[str, Any]:
    """
    Reads the user message and decides which of the 5 tools to call.

    Uses keyword matching for speed and reliability.
    Falls back to 'log_interaction' (Tool 1) for any new meeting notes.
    """
    user_msg = state.get("user_message", "").lower()

    # ----- Tool 3: Search HCP History -----
    history_keywords = [
        "history", "previous interaction", "past interaction",
        "show previous", "show history", "previous meetings",
        "past meetings", "show records"
    ]
    if any(k in user_msg for k in history_keywords):
        return {"selected_tool": "search_hcp_history"}

    # ----- Tool 2: Edit Interaction -----
    # Catches: "correction", "sorry", "actually", "mistake", "wrong", "change", "update", "edit"
    edit_keywords = [
        "correction", "correct", "sorry", "actually", "mistake",
        "wrong", "change name", "change doctor", "change the", "update the",
        "update sentiment", "edit", "fix the", "it was actually",
        "the name was", "not dr", "not the"
    ]
    if any(k in user_msg for k in edit_keywords):
        return {"selected_tool": "edit_interaction"}

    # ----- Tool 5: Next Best Action Recommendation -----
    recommend_keywords = [
        "recommend", "next action", "next best", "suggest",
        "what should i do", "clinical trial evidence", "what next",
        "follow up suggestion", "advise me"
    ]
    if any(k in user_msg for k in recommend_keywords):
        return {"selected_tool": "recommend_next_action"}

    # ----- Tool 4: Clarify Missing Information -----
    # Triggered when the message is very short, seems incomplete,
    # or mentions a doctor without a proper name.
    clarify_keywords = ["incomplete", "missing", "not sure", "forgot"]
    word_count = len(user_msg.split())
    has_substance = any(k in user_msg for k in [
        "discussed", "shared", "talked about", "presented",
        "sentiment", "outcome", "decided", "agreed", "brochure",
        "sample", "report", "product", "positive", "negative", "neutral"
    ])

    # Detect vague doctor references — no actual name given
    vague_doctor_phrases = [
        "a doctor", "some doctor", "one doctor", "the doctor",
        "a physician", "some physician", "met doctor",
        "met a doc", "visited a doctor", "saw a doctor"
    ]
    has_vague_doctor = any(phrase in user_msg for phrase in vague_doctor_phrases)

    # Check if a proper doctor name (e.g., "Dr. Smith", "Dr John") is present
    import re as _re
    has_proper_doctor_name = bool(_re.search(
        r"(?:dr\.?\s+|doctor\s+)([a-z]{2,})", user_msg, _re.IGNORECASE
    )) and not has_vague_doctor

    if any(k in user_msg for k in clarify_keywords):
        return {"selected_tool": "clarify_missing_information"}

    # Vague doctor mention without a proper name → ask for details
    if has_vague_doctor and not has_proper_doctor_name:
        return {"selected_tool": "clarify_missing_information"}

    # Short messages with no substance → ask for more info
    if word_count < 10 and not has_substance and not has_proper_doctor_name:
        return {"selected_tool": "clarify_missing_information"}

    # ----- Tool 1: Log Interaction (default) -----
    # Any meeting notes, descriptions, or substantive natural language → log it
    return {"selected_tool": "log_interaction"}


# ==========================================
# Node 2: Tool Execution
# ==========================================
def execute_tool_node(state: AgentState) -> Dict[str, Any]:
    """
    Calls the selected tool with the user message and current form data.
    Returns the reply, updated extracted_data, and the tool name that was used.
    """
    tool_name    = state.get("selected_tool", "log_interaction")
    user_message = state.get("user_message", "")
    current_data = state.get("current_form_data") or DEFAULT_FORM_DATA

    # Dispatch to the correct tool
    if tool_name == "edit_interaction":
        result = tool_edit_interaction(user_message, current_data)

    elif tool_name == "search_hcp_history":
        result = tool_search_hcp_history(user_message, current_data)

    elif tool_name == "clarify_missing_information":
        result = tool_clarify_missing_information(user_message, current_data)

    elif tool_name == "recommend_next_action":
        result = tool_recommend_next_action(user_message, current_data)

    else:
        # Default: Tool 1 — Log Interaction
        result = tool_log_interaction(user_message)

    return {
        "reply":          result["reply"],
        "extracted_data": result["extracted_data"],
        "tool_used":      result["tool_used"]
    }


# ==========================================
# Build LangGraph Agent Graph
# ==========================================
def build_crm_agent():
    """
    Constructs the LangGraph StateGraph with two nodes:
      1. intent_classifier  → decides which tool to call
      2. tool_executor      → calls the tool and returns the result
    """
    workflow = StateGraph(AgentState)

    # Register nodes
    workflow.add_node("intent_classifier", classify_intent_node)
    workflow.add_node("tool_executor",     execute_tool_node)

    # Wire the graph: entry → classify → execute → END
    workflow.set_entry_point("intent_classifier")
    workflow.add_edge("intent_classifier", "tool_executor")
    workflow.add_edge("tool_executor", END)

    return workflow.compile()


# Compiled agent — created once at module load time
crm_graph_agent = build_crm_agent()


# ==========================================
# Public Entry Point
# ==========================================
def run_agent(user_message: str, current_form_data: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Called by the FastAPI /chat endpoint.
    Runs the LangGraph agent and returns reply + extracted form data + tool used.
    """
    initial_state: AgentState = {
        "user_message":      user_message,
        "current_form_data": current_form_data or DEFAULT_FORM_DATA,
        "selected_tool":     "",
        "reply":             "",
        "extracted_data":    {},   # starts empty — tools fill this
        "tool_used":         ""
    }

    final_state = crm_graph_agent.invoke(initial_state)

    return {
        "reply":          final_state["reply"],
        "extracted_data": final_state["extracted_data"],
        "tool_used":      final_state["tool_used"]
    }

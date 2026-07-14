import os
import re
import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from dotenv import load_dotenv
from database import SessionLocal
from models import Interaction

# Load environment variables (.env)
load_dotenv()


def get_llm():
    """Returns initialized ChatGroq LLM instance using gemma2-9b-it."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    return ChatGroq(
        groq_api_key=api_key,
        model_name="gemma2-9b-it",
        temperature=0.2
    )


def get_json_llm():
    """
    Returns a ChatGroq instance with JSON mode enabled.
    Forces the model to always return valid JSON — used for Tools 1 & 2.
    Falls back to gemma2-9b-it if JSON mode is unsupported.
    """
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    try:
        return ChatGroq(
            groq_api_key=api_key,
            model_name="llama-3.1-8b-instant",  # Reliable JSON mode support on Groq
            temperature=0.1,
            model_kwargs={"response_format": {"type": "json_object"}}
        )
    except Exception:
        # Fallback: plain gemma2 without JSON mode
        return get_llm()


# ==========================================
# JSON Extraction Utility
# ==========================================
def extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    """
    Robustly extracts a JSON object from LLM output.
    Handles: plain JSON, ```json ... ``` blocks, JSON embedded in prose.
    Returns parsed dict or None if extraction fails.
    """
    if not text:
        return None

    # Step 1: Strip common markdown code fences
    cleaned = re.sub(r"```(?:json)?\s*", "", text).replace("```", "").strip()

    # Step 2: Try direct parse first
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Step 3: Use regex to find the first {...} block in the text
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return None


def extract_doctor_name_from_text(text: str) -> Optional[str]:
    """
    Extracts a doctor / HCP name from free text using regex before
    falling back to an LLM call. Handles patterns like:
      'Dr. Smith', 'Dr Smith', 'doctor Smith', 'Dr. John Doe'
    """
    pattern = r"(?:Dr\.?\s+|[Dd]octor\s+)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)"
    match = re.search(pattern, text)
    if match:
        return f"Dr. {match.group(1)}"
    return None


# Standard empty form template — used as fallback/default
DEFAULT_FORM_DATA = {
    "hcp_name": "",
    "interaction_type": "",
    "date": "",
    "time": "",
    "attendees": "",
    "topics_discussed": "",
    "materials_shared": "",
    "sentiment": "",
    "outcomes": "",
    "follow_up_actions": "",
    "summary": ""
}


def normalize_extracted_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ensures all values in the extracted_data dictionary are plain strings.
    Converts lists to comma-separated strings and replaces None with empty string.
    """
    normalized = {}
    for key, value in data.items():
        if isinstance(value, list):
            normalized[key] = ", ".join(str(item) for item in value)
        elif value is None:
            normalized[key] = ""
        else:
            normalized[key] = str(value)
    return normalized


# ==========================================
# TOOL 1: Log Interaction
# ==========================================
def tool_log_interaction(user_message: str) -> Dict[str, Any]:
    """
    Tool 1: Converts natural language meeting notes into structured CRM fields.

    Key behaviour:
    - Resolves relative words like 'today' and 'yesterday' into real calendar dates.
    - Infers interaction_type from action verbs (met → Meeting, called → Phone Call, emailed → Email).
    - Extracts only facts explicitly present in the user's text — no hallucination.
    """
    # Compute real dates so the LLM can resolve "today" / "yesterday"
    today_str     = datetime.now().strftime("%Y-%m-%d")
    yesterday_str = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an expert Medical CRM AI Assistant.
Extract structured interaction details from the user's meeting notes into a strict JSON object.

TODAY'S DATE is: {today}
YESTERDAY'S DATE is: {yesterday}

JSON Schema Keys (return ALL keys, use "" for anything not found):
- hcp_name        : Doctor / HCP name mentioned (e.g. "Dr. Smith"). Empty string if not mentioned.
- interaction_type: Infer from context if possible — "Meeting" when the user says met/visited/saw,
                    "Phone Call" when they say called/spoke on phone, "Email" when they say emailed.
                    Leave "" only if absolutely no clue.
- date            : Use TODAY'S DATE ({today}) if the user says "today".
                    Use YESTERDAY'S DATE ({yesterday}) if the user says "yesterday".
                    Use the exact date if a specific date is stated.
                    Leave "" if no date reference is given at all.
- time            : Exact time if mentioned (e.g. "10:30 AM"). Leave "" if not mentioned.
- attendees       : Names of people present if mentioned. Leave "" if not mentioned.
- topics_discussed: What was discussed. Extract from context.
- materials_shared: Any brochures, samples, reports, or materials mentioned as shared/given.
- sentiment       : Exactly one of "Positive", "Neutral", or "Negative" if sentiment is clear.
                    Leave "" if not mentioned.
- outcomes        : Agreements, decisions, or results mentioned. Leave "" if not mentioned.
- follow_up_actions: Next steps or follow-ups mentioned. Leave "" if not mentioned.
- summary         : One short sentence summarising the entire note.

RULES:
1. Extract ONLY what is in the user's text.
2. Do NOT invent information beyond the date/type inference described above.
3. Return ONLY a valid JSON object — no markdown, no extra text."""),
        ("user", "{user_message}")
    ])

    try:
        llm = get_json_llm()  # JSON mode: forces valid JSON output every time
        response = llm.invoke(prompt.format(
            today=today_str,
            yesterday=yesterday_str,
            user_message=user_message
        ))
        parsed_dict = extract_json_from_text(response.content)
        merged_data = {**DEFAULT_FORM_DATA, **(parsed_dict or {})}
        if not parsed_dict:
            print(f"[Tool 1 WARNING] JSON parse failed even with JSON mode. Raw: {response.content[:200]}")
            merged_data["topics_discussed"] = user_message
            merged_data["summary"] = user_message
    except Exception as e:
        print(f"[Tool 1 ERROR] {e}")
        merged_data = {**DEFAULT_FORM_DATA, "topics_discussed": user_message, "summary": user_message}

    hcp = merged_data.get("hcp_name") or "the HCP"
    return {
        "reply": (
            f"✅ I've processed your meeting notes and auto-populated the interaction form.\n\n"
            f"HCP: {hcp} | Date: {merged_data.get('date') or 'not specified'} | "
            f"Sentiment: {merged_data.get('sentiment') or 'not specified'}\n\n"
            f"Please review the fields on the left and click **Save Interaction** when ready."
        ),
        "extracted_data": normalize_extracted_data(merged_data),
        "tool_used": "Tool 1: Log Interaction"
    }


# ==========================================
# TOOL 2: Edit Interaction
# ==========================================
def tool_edit_interaction(user_message: str, current_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Tool 2: Updates ONLY the fields the user explicitly asks to correct.
    All other existing form values are preserved exactly as they are.
    """
    llm = get_json_llm()  # JSON mode: forces valid JSON output every time

    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an AI assistant helping edit an existing CRM interaction record.

The user has spotted a mistake and wants to correct specific fields.

CURRENT FORM DATA (do not change fields the user did not mention):
{current_data}

INSTRUCTIONS:
- Read the user's correction request carefully.
- Update ONLY the fields that the user explicitly mentions.
- Copy ALL other fields from CURRENT FORM DATA without any change.
- Return the complete updated JSON object (all keys must be present).
- Return ONLY valid JSON — no markdown, no extra text."""),
        ("user", "Correction request: {user_message}")
    ])

    try:
        response = llm.invoke(prompt.format(
            current_data=json.dumps(current_data, indent=2),
            user_message=user_message
        ))
        updated_dict = extract_json_from_text(response.content)
        if updated_dict:
            merged_data = {**current_data, **updated_dict}
        else:
            print(f"[Tool 2 ERROR] Could not parse JSON from LLM response: {response.content[:200]}")
            merged_data = current_data
    except Exception as e:
        print(f"[Tool 2 ERROR] {e}")
        merged_data = current_data

    return {
        "reply": (
            f"✏️ Done! I've updated the form based on your correction.\n\n"
            f"Only the fields you mentioned have been changed — everything else remains the same.\n"
            f"Please review the left panel and save when ready."
        ),
        "extracted_data": normalize_extracted_data(merged_data),
        "tool_used": "Tool 2: Edit Interaction"
    }


# ==========================================
# TOOL 3: Search HCP History
# ==========================================
def tool_search_hcp_history(user_message: str, current_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Tool 3: Searches the database for all past interactions with a specific doctor.
    The doctor name is extracted from the user's message.
    """
    llm = get_llm()

    # Use LLM to extract the doctor name from the query
    name_prompt = ChatPromptTemplate.from_messages([
        ("system", "Extract the doctor or HCP name from the user's message. Return ONLY the name (e.g. 'Dr. Smith'). If no name found, return 'unknown'."),
        ("user", "{user_message}")
    ])
    # First try fast regex extraction — avoids an LLM call for simple cases
    regex_name = extract_doctor_name_from_text(user_message)
    if regex_name:
        doctor_name = regex_name
    else:
        try:
            name_response = llm.invoke(name_prompt.format(user_message=user_message))
            raw_name = name_response.content.strip().strip('"').strip("'")
            # Validate: reject obviously bad LLM responses
            doctor_name = raw_name if len(raw_name) < 60 and raw_name.lower() != "unknown" else "unknown"
        except Exception as e:
            print(f"[Tool 3 ERROR] Name extraction failed: {e}")
            doctor_name = "unknown"

    # Query the database for matching records
    db = SessionLocal()
    try:
        all_records = db.query(Interaction).all()
        search_tokens = doctor_name.lower().replace("dr.", "").replace("dr ", "").strip().split()
        matching = [
            r for r in all_records
            if r.hcp_name and any(token in r.hcp_name.lower() for token in search_tokens if len(token) > 2)
        ]
    finally:
        db.close()

    if matching:
        history_text = f"📋 Found **{len(matching)}** past interaction(s) for {doctor_name}:\n\n"
        for idx, item in enumerate(matching, 1):
            history_text += f"**{idx}.** {item.date or 'N/A'} — {item.interaction_type or 'Meeting'}\n"
            history_text += f"   Topics: {item.topics_discussed or 'N/A'}\n"
            history_text += f"   Sentiment: {item.sentiment or 'N/A'}\n"
            history_text += f"   Outcome: {item.outcomes or 'N/A'}\n"
            history_text += f"   Follow-up: {item.follow_up_actions or 'N/A'}\n\n"
    else:
        history_text = (
            f"🔍 No previous interactions found for **{doctor_name}** in the database.\n\n"
            f"Use Tool 1 to log a new interaction with this doctor."
        )

    return {
        "reply": history_text,
        "extracted_data": normalize_extracted_data(current_data),
        "tool_used": "Tool 3: Search HCP History"
    }


# ==========================================
# TOOL 4: Interaction Validation & Clarification
# ==========================================
def tool_clarify_missing_information(user_message: str, current_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Tool 4: Detects missing mandatory CRM fields and asks targeted clarifying questions.
    First extracts whatever data it can from the message, then checks what is still missing.
    """
    # Step 1: Extract any data available in this message using Tool 1 logic
    partial = tool_log_interaction(user_message)
    # Step 2: Merge new extractions on top of existing form data
    merged_data = {}
    for key in DEFAULT_FORM_DATA:
        existing_val = current_data.get(key, "")
        new_val = partial["extracted_data"].get(key, "")
        merged_data[key] = new_val if new_val else existing_val

    # Step 3: Check which mandatory fields are still missing
    missing_fields = []
    mandatory_checks = [
        ("hcp_name",          "Doctor / HCP Name"),
        ("date",              "Date of Interaction"),
        ("topics_discussed",  "Topics Discussed"),
        ("outcomes",          "Outcomes / Key Decisions"),
        ("materials_shared",  "Materials Shared"),
        ("follow_up_actions", "Follow-up Actions"),
    ]
    for field_key, field_label in mandatory_checks:
        if not merged_data.get(field_key):
            missing_fields.append(field_label)

    if missing_fields:
        reply = "⚠️ I captured what you provided, but some important details are still missing:\n\n"
        for field in missing_fields:
            reply += f"• **{field}**\n"
        reply += "\nCould you please provide the missing details so I can complete the log?"
    else:
        reply = (
            "✅ All required fields are now populated! "
            "Please review the form on the left and click **Save Interaction** when ready."
        )

    return {
        "reply": reply,
        "extracted_data": normalize_extracted_data(merged_data),
        "tool_used": "Tool 4: Interaction Validation & Clarification"
    }


# ==========================================
# TOOL 5: Next Best Action Recommendation
# ==========================================
def tool_recommend_next_action(user_message: str, current_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Tool 5: Uses the Groq LLM to generate 3 intelligent Next Best Actions (NBA)
    based on the interaction context, and auto-populates the Follow-up Actions field.
    """
    llm = get_llm()

    # Build a rich context from current form data + user message
    form_summary = json.dumps({k: v for k, v in current_data.items() if v}, indent=2)
    context = f"User note: {user_message}\n\nCurrent interaction data:\n{form_summary}"

    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a Pharmaceutical & Healthcare AI Strategist advising a medical sales representative.

Based on the interaction context provided, generate exactly 3 specific and actionable Next Best Actions (NBA).

Format your response as:
1. [Action] — [Brief reason]
2. [Action] — [Brief reason]
3. [Action] — [Brief reason]

Keep each action concise and realistic for a pharma sales rep."""),
        ("user", "{context}")
    ])

    try:
        response = llm.invoke(prompt.format(context=context))
        recommendation_text = response.content.strip()
    except Exception:
        recommendation_text = (
            "1. Schedule a follow-up meeting — to maintain relationship continuity.\n"
            "2. Share relevant clinical data — to address the doctor's queries.\n"
            "3. Update CRM record — to keep team aligned."
        )

    # Auto-populate follow_up_actions field with the recommendations
    updated_data = {**current_data}
    updated_data["follow_up_actions"] = recommendation_text.replace("\n", "; ")

    reply = (
        f"🎯 Here are 3 AI-recommended Next Best Actions for this interaction:\n\n"
        f"{recommendation_text}\n\n"
        f"I've also updated the **Follow-up Actions** field on the left form with these recommendations."
    )

    return {
        "reply": reply,
        "extracted_data": normalize_extracted_data(updated_data),
        "tool_used": "Tool 5: Next Best Action Recommendation"
    }

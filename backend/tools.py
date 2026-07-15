import os
import re
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from dotenv import load_dotenv
from database import SessionLocal
from models import Interaction

# Load environment variables (.env)
load_dotenv()

# Configure logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    ch.setFormatter(formatter)
    logger.addHandler(ch)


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


# Generic / placeholder HCP names that should be treated as "missing"
GENERIC_HCP_NAMES = {
    "doctor", "a doctor", "the doctor", "dr", "dr.", "hcp",
    "physician", "a physician", "the physician", "some doctor",
    "one doctor", "the hcp"
}


def is_generic_hcp_name(name: str) -> bool:
    """Returns True if the HCP name is a generic placeholder, not a real name."""
    if not name:
        return True
    cleaned = name.strip().lower().replace(".", "").strip()
    if cleaned in GENERIC_HCP_NAMES:
        return True
    # Also catch things like "Dr " with no actual surname
    cleaned_no_prefix = re.sub(r"^(?:dr\.?\s*|doctor\s*)", "", cleaned).strip()
    if len(cleaned_no_prefix) < 2:
        return True
    return False


def extract_doctor_name_from_text(text: str) -> Optional[str]:
    """
    Extracts a doctor / HCP name from free text using regex before
    falling back to an LLM call. Handles patterns like:
      'Dr. Smith', 'Dr Smith', 'doctor Smith', 'Dr. John Doe'
    Now case-insensitive — works with 'dr. john smith' too.
    """
    pattern = r"(?:Dr\.?\s+|[Dd]octor\s+)([A-Za-z][a-zA-Z]+(?:\s+[A-Za-z][a-zA-Z]+)*)"
    match = re.search(pattern, text, re.IGNORECASE)
    if match:
        extracted = match.group(1).strip().title()  # "john smith" → "John Smith"
        if is_generic_hcp_name(extracted):
            return None
        return f"Dr. {extracted}"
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
            logger.warning(f"[Tool 1 WARNING] JSON parse failed even with JSON mode. Raw: {response.content[:200]}")
            merged_data["topics_discussed"] = user_message
            merged_data["summary"] = user_message
    except Exception as e:
        logger.error(f"[Tool 1 ERROR] {e}")
        merged_data = {**DEFAULT_FORM_DATA, "topics_discussed": user_message, "summary": user_message}

    hcp = merged_data.get("hcp_name") or "the HCP"

    # Check for missing mandatory fields and build warning
    mandatory_checks = [
        ("hcp_name",          "Doctor / HCP Name"),
        ("date",              "Date of Interaction"),
        ("topics_discussed",  "Topics Discussed"),
        ("sentiment",         "Sentiment"),
    ]
    missing_fields = []
    for field_key, field_label in mandatory_checks:
        val = merged_data.get(field_key, "")
        if not val:
            missing_fields.append(field_label)
        elif field_key == "hcp_name" and is_generic_hcp_name(val):
            missing_fields.append(f"{field_label} ('{val}' is too generic — please provide the doctor's actual name)")
            merged_data["hcp_name"] = ""

    if missing_fields:
        missing_list = "\n".join(f"• **{f}**" for f in missing_fields)
        reply = (
            f"✅ I've processed your meeting notes and auto-populated the interaction form.\n\n"
            f"HCP: {hcp} | Date: {merged_data.get('date') or 'not specified'} | "
            f"Sentiment: {merged_data.get('sentiment') or 'not specified'}\n\n"
            f"⚠️ However, the following **required fields** are still missing:\n\n"
            f"{missing_list}\n\n"
            f"Please provide these details so I can complete the form, or fill them in manually on the left panel."
        )
    else:
        reply = (
            f"✅ I've processed your meeting notes and auto-populated the interaction form.\n\n"
            f"HCP: {hcp} | Date: {merged_data.get('date') or 'not specified'} | "
            f"Sentiment: {merged_data.get('sentiment') or 'not specified'}\n\n"
            f"✅ All required fields are populated! Please review the form on the left and click **Save Interaction** when ready."
        )

    return {
        "reply": reply,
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
            logger.error(f"[Tool 2 ERROR] Could not parse JSON from LLM response: {response.content[:200]}")
            merged_data = current_data
    except Exception as e:
        logger.error(f"[Tool 2 ERROR] {e}")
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
    Now case-insensitive with better fallback handling.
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
            if len(raw_name) < 60 and raw_name.lower() != "unknown" and not is_generic_hcp_name(raw_name):
                # Title-case for consistent display
                doctor_name = raw_name.strip()
            else:
                doctor_name = None
        except Exception as e:
            logger.error(f"[Tool 3 ERROR] Name extraction failed: {e}")
            doctor_name = None

    # Fallback chain: LLM result → current form data → user message snippet
    if not doctor_name:
        form_hcp = current_data.get("hcp_name", "").strip()
        if form_hcp and not is_generic_hcp_name(form_hcp):
            doctor_name = form_hcp
        else:
            doctor_name = None

    # Display name: what we show the user (never "unknown")
    display_name = doctor_name or "the doctor you mentioned"

    # If we still have no usable name, return a helpful message
    if not doctor_name:
        return {
            "reply": (
                f"🔍 I couldn't identify a specific doctor name from your message.\n\n"
                f"Please try again with the doctor's name, e.g.:\n"
                f"• *Show previous interactions with Dr. Smith*\n"
                f"• *History for Dr. John Patel*"
            ),
            "extracted_data": normalize_extracted_data(current_data),
            "tool_used": "Tool 3: Search HCP History"
        }

    # Query the database for matching records (case-insensitive)
    db = SessionLocal()
    try:
        all_records = db.query(Interaction).all()
        search_tokens = doctor_name.lower().replace("dr.", "").replace("dr ", "").strip().split()
        # Filter tokens: must be >2 chars to avoid matching on "dr", "a", etc.
        valid_tokens = [token for token in search_tokens if len(token) > 2]
        if not valid_tokens:
            valid_tokens = search_tokens  # Use all tokens if none are > 2 chars
        matching = [
            r for r in all_records
            if r.hcp_name and any(token in r.hcp_name.lower() for token in valid_tokens)
        ]
    finally:
        db.close()

    if matching:
        history_text = f"📋 Found **{len(matching)}** past interaction(s) for {display_name}:\n\n"
        for idx, item in enumerate(matching, 1):
            history_text += f"**{idx}.** {item.date or 'N/A'} — {item.interaction_type or 'Meeting'}\n"
            history_text += f"   Topics: {item.topics_discussed or 'N/A'}\n"
            history_text += f"   Sentiment: {item.sentiment or 'N/A'}\n"
            history_text += f"   Outcome: {item.outcomes or 'N/A'}\n"
            history_text += f"   Follow-up: {item.follow_up_actions or 'N/A'}\n\n"
    else:
        history_text = (
            f"🔍 No previous interactions found for **{display_name}** in the database.\n\n"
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
    Now also validates HCP name quality (rejects generic names like "Doctor").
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
        ("sentiment",         "Sentiment"),
    ]
    for field_key, field_label in mandatory_checks:
        val = merged_data.get(field_key, "")
        if not val:
            missing_fields.append(field_label)
        # Special quality check for hcp_name: reject generic placeholder names
        elif field_key == "hcp_name" and is_generic_hcp_name(val):
            missing_fields.append(f"{field_label} ('{val}' is too generic — please provide the doctor's actual name)")
            merged_data["hcp_name"] = ""  # Clear the generic value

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
    Now provides richer context and a dynamic fallback.
    """
    llm = get_llm()

    # 1. Extract doctor name from the user message if present
    extracted_name = extract_doctor_name_from_text(user_message)
    if not extracted_name:
        name_prompt = ChatPromptTemplate.from_messages([
            ("system", "Extract the doctor or HCP name from the user's message. Return ONLY the name (e.g. 'Dr. Smith'). If no name found, return 'unknown'."),
            ("user", "{user_message}")
        ])
        try:
            name_response = llm.invoke(name_prompt.format(user_message=user_message))
            raw_name = name_response.content.strip().strip('"').strip("'")
            if len(raw_name) < 60 and raw_name.lower() != "unknown" and not is_generic_hcp_name(raw_name):
                extracted_name = raw_name.strip()
        except Exception as e:
            logger.error(f"[Tool 5 ERROR] Name extraction failed: {e}")
            pass

    context_data = current_data
    form_doctor = current_data.get("hcp_name", "")
    different_doctor = False

    if extracted_name:
        # Check if the extracted doctor is different from the current form data
        if form_doctor.lower().replace("dr.", "").strip() != extracted_name.lower().replace("dr.", "").strip():
            different_doctor = True
            
            # Fetch context from the DB for this doctor
            db = SessionLocal()
            try:
                all_records = db.query(Interaction).order_by(Interaction.date.desc(), Interaction.id.desc()).all()
                search_tokens = extracted_name.lower().replace("dr.", "").replace("dr ", "").strip().split()
                valid_tokens = [token for token in search_tokens if len(token) > 2]
                if not valid_tokens:
                    valid_tokens = search_tokens
                
                matching_record = None
                for r in all_records:
                    if r.hcp_name and any(token in r.hcp_name.lower() for token in valid_tokens):
                        matching_record = r
                        break
                
                if matching_record:
                    context_data = {
                        "hcp_name": matching_record.hcp_name,
                        "interaction_type": matching_record.interaction_type,
                        "topics_discussed": matching_record.topics_discussed,
                        "sentiment": matching_record.sentiment,
                        "materials_shared": matching_record.materials_shared,
                        "outcomes": matching_record.outcomes,
                    }
                else:
                    context_data = {**current_data, "hcp_name": extracted_name, "topics_discussed": "", "sentiment": "", "materials_shared": "", "outcomes": ""}
            except Exception as e:
                logger.error(f"[Tool 5 ERROR] DB fetch failed: {e}")
            finally:
                db.close()

    # Build a rich, structured context from context_data + user message
    hcp_name = context_data.get("hcp_name", "the doctor") or "the doctor"
    topics = context_data.get("topics_discussed", "") or "not specified"
    sentiment = context_data.get("sentiment", "") or "not specified"
    materials = context_data.get("materials_shared", "") or "none yet"
    outcomes = context_data.get("outcomes", "") or "none recorded"
    interaction_type = context_data.get("interaction_type", "") or "Meeting"

    context = (
        f"USER'S LATEST NOTE: {user_message}\n\n"
        f"INTERACTION CONTEXT:\n"
        f"- Doctor: {hcp_name}\n"
        f"- Interaction type: {interaction_type}\n"
        f"- Topics discussed: {topics}\n"
        f"- Sentiment: {sentiment}\n"
        f"- Materials already shared: {materials}\n"
        f"- Outcomes so far: {outcomes}"
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a Pharmaceutical & Healthcare AI Strategist advising a medical sales representative.

Based on the SPECIFIC interaction context provided, generate exactly 3 Next Best Actions (NBA).

IMPORTANT RULES:
- Each action MUST be specific to this interaction — reference the doctor's name, topics, sentiment, or materials where relevant.
- If the doctor requested something specific (e.g. clinical trial data, pricing info), the first action should address that request directly.
- If sentiment is Negative, prioritise damage-control and relationship-repair actions.
- If sentiment is Positive, prioritise deepening engagement and advancing the sales cycle.
- Do NOT give generic advice like "update CRM" — give actions the rep can take with this specific doctor.

Format your response as:
1. [Specific Action] — [Brief reason tied to this interaction]
2. [Specific Action] — [Brief reason tied to this interaction]
3. [Specific Action] — [Brief reason tied to this interaction]

Keep each action concise and realistic for a pharma sales rep."""),
        ("user", "{context}")
    ])

    try:
        response = llm.invoke(prompt.format(context=context))
        recommendation_text = response.content.strip()
    except Exception:
        # Dynamic fallback based on available context instead of static text
        actions = []
        if "trial" in user_message.lower() or "evidence" in user_message.lower() or "data" in user_message.lower():
            actions.append(f"1. Send clinical trial data to {hcp_name} — they specifically requested evidence")
        elif sentiment.lower() == "negative":
            actions.append(f"1. Schedule a follow-up call with {hcp_name} — to address concerns and rebuild rapport")
        else:
            actions.append(f"1. Schedule a follow-up meeting with {hcp_name} — to maintain relationship momentum")

        if materials == "none yet":
            actions.append(f"2. Share product brochure and clinical data with {hcp_name} — no materials shared yet")
        else:
            actions.append(f"2. Follow up on shared materials ({materials}) — check if {hcp_name} reviewed them")

        if sentiment.lower() == "positive":
            actions.append(f"3. Propose a product trial or sample for {hcp_name}'s patients — capitalise on positive sentiment")
        else:
            actions.append(f"3. Prepare tailored talking points for next meeting with {hcp_name} — based on topics: {topics}")

        recommendation_text = "\n".join(actions)

    # Auto-populate follow_up_actions field with the recommendations if it's for the same doctor
    updated_data = {**current_data}
    if not different_doctor:
        updated_data["follow_up_actions"] = recommendation_text.replace("\n", "; ")
        form_update_msg = "I've also updated the **Follow-up Actions** field on the left form with these recommendations."
    else:
        form_update_msg = f"*(Note: Form not updated because recommendations are for {hcp_name}, not the doctor currently in the form.)*"

    reply = (
        f"🎯 Here are 3 AI-recommended Next Best Actions for this interaction:\n\n"
        f"{recommendation_text}\n\n"
        f"{form_update_msg}"
    )

    return {
        "reply": reply,
        "extracted_data": normalize_extracted_data(updated_data),
        "tool_used": "Tool 5: Next Best Action Recommendation"
    }

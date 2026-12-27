# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# LangGraph StateGraph orchestrating natural-language Create, Read, Update, and Delete workflows via FastMCP.
import json
import re
from datetime import date
from typing import Any, Dict, List

from langgraph.graph import END, START, StateGraph

from .llm import invoke_llm_json, invoke_llm_text
from .mcp_client import call_mcp_tool
from .state import AgentState

REQUIRED_FIELDS = [
    "first_name",
    "last_name",
    "street_address",
    "city",
    "state",
    "zip",
    "telephone",
    "email",
    "survey_date",
    "liked_most",
    "interest_source",
    "recommendation",
]

FIELD_LABELS = {
    "first_name": "First name",
    "last_name": "Last name",
    "street_address": "Street address",
    "city": "City",
    "state": "State",
    "zip": "ZIP code (5-digit, e.g. 22030)",
    "telephone": "Telephone number",
    "email": "Email address",
    "survey_date": "Survey date (YYYY-MM-DD)",
    "liked_most": "What they liked most (students, location, campus, atmosphere, dorm rooms, sports)",
    "interest_source": "How they became interested (friends, television, internet, other)",
    "recommendation": "Likelihood of recommending (Very Likely, Likely, Unlikely)",
}

LIKED_VALID = {"students", "location", "campus", "atmosphere", "dorm rooms", "sports"}
LIKED_MAP = {
    "dorm": "dorm rooms",
    "dorms": "dorm rooms",
    "dorm room": "dorm rooms",
    "dorm rooms": "dorm rooms",
    "student": "students",
    "students": "students",
    "location": "location",
    "campus": "campus",
    "atmosphere": "atmosphere",
    "sport": "sports",
    "sports": "sports",
}
INTEREST_MAP = {
    "friends": "friends",
    "friend": "friends",
    "television": "television",
    "tv": "television",
    "internet": "internet",
    "online": "internet",
    "web": "internet",
    "other": "other",
    "other things": "other",
}
REC_MAP = {
    "very likely": "Very Likely",
    "likely": "Likely",
    "unlikely": "Unlikely",
}


def _clean_extracted_fields(raw: Dict[str, Any]) -> Dict[str, Any]:
    cleaned: Dict[str, Any] = {}
    if not isinstance(raw, dict):
        return cleaned

    for field in ["first_name", "last_name", "street_address", "city", "state", "zip", "telephone", "email", "survey_date"]:
        val = raw.get(field)
        if val is not None and str(val).strip() != "":
            cleaned[field] = str(val).strip()

    if raw.get("liked_most"):
        items = raw["liked_most"]
        if isinstance(items, str):
            items = [x.strip() for x in items.split(",") if x.strip()]
        if isinstance(items, list):
            mapped = []
            for item in items:
                k = str(item).strip().lower()
                if k in LIKED_MAP:
                    mapped.append(LIKED_MAP[k])
                elif k in LIKED_VALID:
                    mapped.append(k)
            if mapped:
                cleaned["liked_most"] = list(dict.fromkeys(mapped))

    if raw.get("interest_source"):
        k = str(raw["interest_source"]).strip().lower()
        if k in INTEREST_MAP:
            cleaned["interest_source"] = INTEREST_MAP[k]

    if raw.get("recommendation"):
        k = str(raw["recommendation"]).strip().lower()
        if k in REC_MAP:
            cleaned["recommendation"] = REC_MAP[k]

    return cleaned


def _format_survey_block(survey: Dict[str, Any]) -> str:
    liked = survey.get("liked_most", [])
    liked_str = ", ".join(liked) if isinstance(liked, list) else str(liked)
    lines = []
    if survey.get("id") is not None:
        lines.append(f"- **Survey ID:** #{survey['id']}")
    lines.extend(
        [
            f"- **Name:** {survey.get('first_name', '')} {survey.get('last_name', '')}",
            f"- **Address:** {survey.get('street_address', '')}, {survey.get('city', '')}, {survey.get('state', '')} {survey.get('zip', '')}",
            f"- **Phone:** {survey.get('telephone', '')}",
            f"- **Email:** {survey.get('email', '')}",
            f"- **Survey Date:** {survey.get('survey_date', '')}",
            f"- **Liked Most:** {liked_str}",
            f"- **Interest Source:** {survey.get('interest_source', '')}",
            f"- **Recommendation:** {survey.get('recommendation', '')}",
        ]
    )
    return "\n".join(lines)


# -------------------- NODES --------------------

async def input_node(state: AgentState) -> Dict[str, Any]:
    """Receive user query and append it to conversation history."""
    messages = list(state.get("messages") or [])
    messages.append({"role": "user", "content": state["user_query"]})
    return {
        "messages": messages,
        "tool_calls_log": [],
        "tool_outputs": None,
        "selected_tool": None,
        "selected_tool_args": {},
        "final_response": "",
    }


async def classify_intent_node(state: AgentState) -> Dict[str, Any]:
    """LLM node that classifies user intent while honoring active multi-turn flows and confirmations."""
    query = state["user_query"].strip()
    lower = query.lower()
    pending_action = state.get("pending_action")
    active_flow = state.get("active_flow")

    # Fast deterministic checks for clear cancel/confirm words when waiting on confirmation
    cancel_words = {"no", "cancel", "stop", "nevermind", "never mind", "abort", "don't", "do not"}
    confirm_words = {"yes", "y", "confirm", "approved", "approve", "ok", "okay", "sure", "go ahead", "submit", "proceed", "delete it", "do it"}

    if pending_action:
        if lower in confirm_words or lower.startswith("yes,") or lower.startswith("yes "):
            return {"intent": "confirm", "confirmation": True}
        if lower in cancel_words or lower.startswith("no,") or lower.startswith("no "):
            return {"intent": "cancel", "confirmation": False}

    if lower in {"cancel", "stop", "nevermind", "never mind", "reset"} and (active_flow or pending_action):
        return {"intent": "cancel", "confirmation": False}

    system_prompt = """You are the intent router for a Student Survey AI Assistant.
Classify the user's latest message into EXACTLY ONE intent:
- "create": user wants to create/add a new survey, OR is providing missing fields / modifying a draft during an active create flow.
- "read": user wants to list, view, search, filter, or count surveys.
- "update": user wants to edit/update/change an existing survey, OR is picking a survey ID during update_select.
- "delete": user wants to delete/remove an existing survey, OR is picking a survey ID during delete_select.
- "confirm": user is explicitly confirming/approving a pending_action (create, update, or delete).
- "cancel": user is declining/canceling a pending_action or active_flow.
- "general": greetings, help requests, or unrelated questions.

Return JSON: {"intent": "<one of the above>"}"""

    user_prompt = json.dumps(
        {
            "user_message": query,
            "pending_action": pending_action,
            "active_flow": active_flow,
            "has_draft_survey": bool(state.get("draft_survey")),
            "missing_fields": state.get("missing_fields", []),
        }
    )
    parsed = await invoke_llm_json(system_prompt, user_prompt)
    intent = str(parsed.get("intent", "general")).strip().lower()

    valid_intents = {"create", "read", "update", "delete", "confirm", "cancel", "general"}
    if intent not in valid_intents:
        intent = "create" if active_flow == "create" else "general"

    # Guard: cannot confirm if there is no pending action
    if intent == "confirm" and not pending_action:
        intent = "general"

    return {
        "intent": intent,
        "confirmation": True if intent == "confirm" else (False if intent == "cancel" else None),
    }


def route_by_intent(state: AgentState) -> str:
    intent = state.get("intent", "general")
    if intent == "create":
        return "extract_create_fields"
    if intent == "read":
        return "plan_read"
    if intent == "update":
        return "resolve_update"
    if intent == "delete":
        return "resolve_delete"
    if intent == "confirm":
        return "prepare_confirmed_tool"
    if intent == "cancel":
        return "cancel_action"
    return "general_help"


# ---------- CREATE BRANCH ----------

async def extract_create_fields_node(state: AgentState) -> Dict[str, Any]:
    """Extract survey fields from natural language and merge into the draft survey."""
    today_str = date.today().isoformat()
    existing_draft = dict(state.get("draft_survey") or {})

    system_prompt = f"""Extract any student survey fields mentioned in the user's message.
Today's date is {today_str}. If the user says "today", use "{today_str}".
Only include fields explicitly stated or clearly implied by the user; omit unknown fields.
Allowed field keys:
- first_name (string)
- last_name (string)
- street_address (string)
- city (string)
- state (string, e.g. VA)
- zip (string, 5 digits like 22030)
- telephone (string)
- email (string)
- survey_date (string in YYYY-MM-DD format)
- liked_most (list of strings from: students, location, campus, atmosphere, dorm rooms, sports)
- interest_source (string from: friends, television, internet, other)
- recommendation (string from: Very Likely, Likely, Unlikely)

Return JSON with only the extracted keys."""

    user_prompt = json.dumps(
        {
            "current_draft": existing_draft,
            "missing_fields": state.get("missing_fields", []),
            "user_message": state["user_query"],
        }
    )
    extracted = _clean_extracted_fields(await invoke_llm_json(system_prompt, user_prompt))

    # Merge liked_most instead of overwriting unless user explicitly replaced it
    if "liked_most" in extracted and "liked_most" in existing_draft:
        merged_likes = list(dict.fromkeys(existing_draft["liked_most"] + extracted["liked_most"]))
        extracted["liked_most"] = merged_likes

    merged = {**existing_draft, **extracted}
    return {"draft_survey": merged, "active_flow": "create", "pending_action": None}


async def validate_create_node(state: AgentState) -> Dict[str, Any]:
    """Validate all 12 required fields and basic formats on the draft survey."""
    draft = dict(state.get("draft_survey") or {})
    missing: List[str] = []

    for field in REQUIRED_FIELDS:
        val = draft.get(field)
        if val is None or val == "" or (isinstance(val, list) and len(val) == 0):
            missing.append(field)

    # Light format checks for already-provided fields
    if "zip" not in missing and not re.match(r"^\d{5}(-\d{4})?$", str(draft["zip"])):
        draft.pop("zip", None)
        missing.append("zip")
    if "email" not in missing and "@" not in str(draft["email"]):
        draft.pop("email", None)
        missing.append("email")
    if "survey_date" not in missing:
        try:
            date.fromisoformat(str(draft["survey_date"]))
        except ValueError:
            draft.pop("survey_date", None)
            missing.append("survey_date")

    return {"draft_survey": draft, "missing_fields": missing}


def route_create_validation(state: AgentState) -> str:
    return "ask_missing_fields" if state.get("missing_fields") else "summarize_create"


async def ask_missing_fields_node(state: AgentState) -> Dict[str, Any]:
    """Ask follow-up questions to collect remaining required survey fields."""
    draft = state.get("draft_survey") or {}
    missing = state.get("missing_fields") or []

    captured_lines = []
    for k, v in draft.items():
        label = FIELD_LABELS.get(k, k)
        val_str = ", ".join(v) if isinstance(v, list) else str(v)
        captured_lines.append(f"- **{label}:** {val_str}")

    missing_lines = [f"- {FIELD_LABELS.get(f, f)}" for f in missing]

    parts = []
    if captured_lines:
        parts.append("Here is what I have so far for the new survey:\n" + "\n".join(captured_lines))
    parts.append("To finish creating this survey, please provide the remaining required details:\n" + "\n".join(missing_lines))
    parts.append("*(You can reply with all of them in one message, or type **cancel** to stop.)*")

    return {"final_response": "\n\n".join(parts), "active_flow": "create"}


async def summarize_create_node(state: AgentState) -> Dict[str, Any]:
    """Show the complete survey summary and request explicit confirmation before calling create_survey."""
    draft = state.get("draft_survey") or {}
    summary = _format_survey_block(draft)
    msg = (
        "I have all the details needed for the new survey:\n\n"
        f"{summary}\n\n"
        "**Do you want me to submit and create this survey?** (Reply **Yes** to confirm, **No** to cancel, or tell me any field you want to change.)"
    )
    return {
        "pending_action": "create",
        "active_flow": None,
        "final_response": msg,
    }


# ---------- READ BRANCH ----------

async def plan_read_node(state: AgentState) -> Dict[str, Any]:
    """Select the appropriate MCP read tool and filter arguments from natural language."""
    today_str = date.today().isoformat()
    system_prompt = f"""You are a tool planner for querying Student Surveys. Today is {today_str}.
Choose ONE MCP read tool and its arguments:
1. "list_surveys" — args: {{}} (use for "show all surveys", counts across all records, or general summaries)
2. "get_survey_by_id" — args: {{"survey_id": <int>}} (use when a specific numeric survey ID is requested)
3. "search_surveys" — args (all optional):
   - "name": partial/full student name
   - "liked_most": one of "students", "location", "campus", "atmosphere", "dorm rooms", "sports"
   - "interest_source": one of "friends", "television", "internet", "other"
   - "recommendation": one of "Very Likely", "Likely", "Unlikely"
   - "date_from": "YYYY-MM-DD"
   - "date_to": "YYYY-MM-DD"
   - "city": string
   - "state": string

Return JSON: {{"tool": "<tool_name>", "args": {{...}}}}"""

    parsed = await invoke_llm_json(system_prompt, state["user_query"])
    tool = parsed.get("tool", "list_surveys")
    if tool not in {"list_surveys", "get_survey_by_id", "search_surveys"}:
        tool = "list_surveys"
    args = parsed.get("args") if isinstance(parsed.get("args"), dict) else {}
    return {"selected_tool": tool, "selected_tool_args": args}


# ---------- UPDATE BRANCH ----------

async def resolve_update_node(state: AgentState) -> Dict[str, Any]:
    """Identify target survey via MCP lookup, extract proposed changes, and ask for confirmation."""
    today_str = date.today().isoformat()
    logs = list(state.get("tool_calls_log") or [])
    existing_changes = dict(state.get("pending_changes") or {})

    system_prompt = f"""Extract the target survey identifier and the fields to update from the user's request.
Today's date is {today_str}.
Return JSON:
{{
  "survey_id": <int or null>,
  "name": <string or null>,
  "changes": {{
    // only fields the user wants changed:
    // first_name, last_name, street_address, city, state, zip, telephone, email, survey_date (YYYY-MM-DD),
    // liked_most (list from: students, location, campus, atmosphere, dorm rooms, sports),
    // interest_source (friends, television, internet, other),
    // recommendation (Very Likely, Likely, Unlikely)
  }}
}}"""

    parsed = await invoke_llm_json(
        system_prompt,
        json.dumps(
            {
                "user_message": state["user_query"],
                "previous_pending_changes": existing_changes,
                "candidate_surveys": state.get("candidate_surveys", []),
            }
        ),
    )

    survey_id = parsed.get("survey_id")
    name = parsed.get("name")
    new_changes = _clean_extracted_fields(parsed.get("changes") or {})
    merged_changes = {**existing_changes, **new_changes}

    if not merged_changes:
        return {
            "final_response": "Please specify which field(s) you would like to update (for example: *\"Change John Doe's recommendation to Likely\"*)."
        }

    target: Dict[str, Any] | None = None
    if survey_id is not None:
        args = {"survey_id": int(survey_id)}
        res = await call_mcp_tool("get_survey_by_id", args)
        logs.append({"tool": "get_survey_by_id", "args": args, "status": res.get("status", "ok")})
        if res.get("status") == "ok":
            target = res["survey"]
        else:
            return {
                "tool_calls_log": logs,
                "final_response": f"I could not find a survey with ID #{survey_id}.",
            }
    elif name:
        args = {"name": str(name)}
        res = await call_mcp_tool("search_surveys", args)
        logs.append({"tool": "search_surveys", "args": args, "status": res.get("status", "ok")})
        matches = res.get("surveys", [])
        if not matches:
            return {
                "tool_calls_log": logs,
                "final_response": f"I could not find any survey matching **{name}**.",
            }
        if len(matches) > 1:
            options = "\n".join(
                f"- **ID #{m['id']}**: {m['first_name']} {m['last_name']} ({m['email']}, date: {m['survey_date']})"
                for m in matches
            )
            return {
                "tool_calls_log": logs,
                "active_flow": "update_select",
                "candidate_surveys": matches,
                "pending_changes": merged_changes,
                "final_response": f"I found multiple surveys matching **{name}**:\n\n{options}\n\nWhich survey ID would you like to update?",
            }
        target = matches[0]
    else:
        return {
            "pending_changes": merged_changes,
            "final_response": "Which student's survey (name or survey ID) would you like to update?",
        }

    diff_lines = []
    for k, new_val in merged_changes.items():
        old_val = target.get(k)
        old_str = ", ".join(old_val) if isinstance(old_val, list) else str(old_val)
        new_str = ", ".join(new_val) if isinstance(new_val, list) else str(new_val)
        diff_lines.append(f"- **{FIELD_LABELS.get(k, k)}:** `{old_str}` → `{new_str}`")

    msg = (
        f"I found **{target['first_name']} {target['last_name']}**'s survey (ID **#{target['id']}**, submitted on {target['survey_date']}).\n\n"
        "**Proposed changes:**\n"
        + "\n".join(diff_lines)
        + "\n\n**Do you want me to apply this update?** (Reply **Yes** to confirm or **No** to cancel.)"
    )
    return {
        "tool_calls_log": logs,
        "target_survey_id": target["id"],
        "target_survey": target,
        "pending_changes": merged_changes,
        "pending_action": "update",
        "active_flow": None,
        "candidate_surveys": [],
        "final_response": msg,
    }


# ---------- DELETE BRANCH ----------

async def resolve_delete_node(state: AgentState) -> Dict[str, Any]:
    """Identify target survey via MCP lookup, display details, and enforce explicit delete confirmation."""
    logs = list(state.get("tool_calls_log") or [])

    system_prompt = """Extract the target survey identifier to delete from the user's message.
Return JSON: {"survey_id": <int or null>, "name": <string or null>}"""

    parsed = await invoke_llm_json(
        system_prompt,
        json.dumps(
            {
                "user_message": state["user_query"],
                "candidate_surveys": state.get("candidate_surveys", []),
            }
        ),
    )

    survey_id = parsed.get("survey_id")
    name = parsed.get("name")

    target: Dict[str, Any] | None = None
    if survey_id is not None:
        args = {"survey_id": int(survey_id)}
        res = await call_mcp_tool("get_survey_by_id", args)
        logs.append({"tool": "get_survey_by_id", "args": args, "status": res.get("status", "ok")})
        if res.get("status") == "ok":
            target = res["survey"]
        else:
            return {
                "tool_calls_log": logs,
                "final_response": f"I could not find a survey with ID #{survey_id}.",
            }
    elif name:
        args = {"name": str(name)}
        res = await call_mcp_tool("search_surveys", args)
        logs.append({"tool": "search_surveys", "args": args, "status": res.get("status", "ok")})
        matches = res.get("surveys", [])
        if not matches:
            return {
                "tool_calls_log": logs,
                "final_response": f"I could not find any survey matching **{name}**.",
            }
        if len(matches) > 1:
            options = "\n".join(
                f"- **ID #{m['id']}**: {m['first_name']} {m['last_name']} ({m['email']}, date: {m['survey_date']})"
                for m in matches
            )
            return {
                "tool_calls_log": logs,
                "active_flow": "delete_select",
                "candidate_surveys": matches,
                "final_response": f"I found multiple surveys matching **{name}**:\n\n{options}\n\nPlease specify which survey ID you want to delete.",
            }
        target = matches[0]
    else:
        return {
            "final_response": "Please tell me the student's name or survey ID you would like to delete (for example: *\"Delete John Doe's survey\"*)."
        }

    details = _format_survey_block(target)
    msg = (
        f"I found **{target['first_name']} {target['last_name']}**'s survey submitted on **{target['survey_date']}**:\n\n"
        f"{details}\n\n"
        "**Do you want me to permanently delete this survey?** (Reply **Yes** to confirm or **No** to cancel.)"
    )
    return {
        "tool_calls_log": logs,
        "target_survey_id": target["id"],
        "target_survey": target,
        "pending_action": "delete",
        "active_flow": None,
        "candidate_surveys": [],
        "final_response": msg,
    }


# ---------- CONFIRM / EXECUTE / CANCEL / RESPONSE ----------

async def prepare_confirmed_tool_node(state: AgentState) -> Dict[str, Any]:
    """Map the confirmed pending_action to its exact FastMCP write/delete tool call."""
    action = state.get("pending_action")
    if action == "create":
        return {"selected_tool": "create_survey", "selected_tool_args": dict(state.get("draft_survey") or {})}
    if action == "update":
        args = {"survey_id": state["target_survey_id"], **(state.get("pending_changes") or {})}
        return {"selected_tool": "update_survey", "selected_tool_args": args}
    if action == "delete":
        return {"selected_tool": "delete_survey", "selected_tool_args": {"survey_id": state["target_survey_id"]}}
    return {"selected_tool": None, "selected_tool_args": {}}


async def execute_mcp_tool_node(state: AgentState) -> Dict[str, Any]:
    """Execute the chosen FastMCP tool against the backend MCP server."""
    tool_name = state.get("selected_tool")
    args = state.get("selected_tool_args") or {}
    logs = list(state.get("tool_calls_log") or [])

    if not tool_name:
        return {"tool_outputs": {"status": "error", "message": "No tool selected."}}

    try:
        output = await call_mcp_tool(tool_name, args)
        logs.append({"tool": tool_name, "args": args, "status": output.get("status", "ok")})
    except Exception as exc:
        output = {"status": "error", "message": f"MCP tool call failed: {exc}"}
        logs.append({"tool": tool_name, "args": args, "status": "error"})

    # Reset pending workflow state after write/delete execution
    updates: Dict[str, Any] = {"tool_outputs": output, "tool_calls_log": logs}
    if tool_name in {"create_survey", "update_survey", "delete_survey"}:
        updates.update(
            {
                "pending_action": None,
                "active_flow": None,
                "confirmation": None,
                "draft_survey": {},
                "missing_fields": [],
                "target_survey_id": None,
                "target_survey": None,
                "pending_changes": {},
                "candidate_surveys": [],
            }
        )
    return updates


async def format_response_node(state: AgentState) -> Dict[str, Any]:
    """Turn MCP tool JSON outputs into a clear, user-friendly response."""
    tool_name = state.get("selected_tool")
    output = state.get("tool_outputs") or {}

    if output.get("status") == "error":
        response_text = f"Sorry, that operation could not be completed: {output.get('message', 'Unknown error')}"
    elif tool_name == "create_survey" and output.get("status") == "created":
        s = output["survey"]
        response_text = (
            f"Survey **#{s['id']}** for **{s['first_name']} {s['last_name']}** has been created successfully!\n\n"
            + _format_survey_block(s)
        )
    elif tool_name == "update_survey" and output.get("status") == "updated":
        s = output["survey"]
        response_text = (
            f"Survey **#{s['id']}** for **{s['first_name']} {s['last_name']}** has been updated successfully!\n\n"
            + _format_survey_block(s)
        )
    elif tool_name == "delete_survey" and output.get("status") == "deleted":
        s = output["deleted_survey"]
        response_text = f"Survey **#{s['id']}** for **{s['first_name']} {s['last_name']}** (submitted {s['survey_date']}) has been permanently deleted."
    else:
        # Read/query operations: let the LLM summarize or answer analytical questions (counts, filters, lists)
        system_prompt = """You are a helpful Student Survey AI Assistant.
Answer the user's question clearly and concisely based ONLY on the JSON tool output provided.
If surveys are returned, format them cleanly with ID, full name, survey date, liked most, interest source, and recommendation.
If the user asked a counting or analytical question (e.g., "How many students..."), compute the exact number from the JSON and list matching names if helpful.
If 0 surveys matched, clearly state that no matching surveys were found."""
        response_text = await invoke_llm_text(
            system_prompt,
            json.dumps({"user_question": state["user_query"], "tool_called": tool_name, "tool_output": output}),
        )

    messages = list(state.get("messages") or [])
    messages.append({"role": "assistant", "content": response_text})
    return {"final_response": response_text, "messages": messages}


async def cancel_action_node(state: AgentState) -> Dict[str, Any]:
    """Cancel any pending confirmation or active draft without touching the database."""
    msg = "No problem — I canceled that action and no changes were made to the database. How else can I help you?"
    messages = list(state.get("messages") or [])
    messages.append({"role": "assistant", "content": msg})
    return {
        "pending_action": None,
        "active_flow": None,
        "confirmation": None,
        "draft_survey": {},
        "missing_fields": [],
        "target_survey_id": None,
        "target_survey": None,
        "pending_changes": {},
        "candidate_surveys": [],
        "final_response": msg,
        "messages": messages,
    }


async def general_help_node(state: AgentState) -> Dict[str, Any]:
    """Respond to greetings or general usage questions."""
    msg = (
        "Hi! I am the **Student Survey AI Assistant**. I can help you manage campus visit surveys in natural language:\n\n"
        "- **Create:** *\"Create a survey for Jane Smith. She liked dorms and campus.\"* (I'll ask for any missing fields.)\n"
        "- **Read / Search:** *\"Show all surveys where students liked dorm rooms.\"* or *\"How many students are unlikely to recommend the school?\"*\n"
        "- **Update:** *\"Change John Doe's recommendation to Likely.\"*\n"
        "- **Delete:** *\"Delete John Doe's survey.\"* (I'll always confirm before deleting.)"
    )
    messages = list(state.get("messages") or [])
    messages.append({"role": "assistant", "content": msg})
    return {"final_response": msg, "messages": messages}


async def record_assistant_reply_node(state: AgentState) -> Dict[str, Any]:
    """Append direct prompt/confirmation messages to conversation history."""
    messages = list(state.get("messages") or [])
    if state.get("final_response"):
        messages.append({"role": "assistant", "content": state["final_response"]})
    return {"messages": messages}


# -------------------- BUILD GRAPH --------------------

def build_agent_graph():
    builder = StateGraph(AgentState)

    builder.add_node("input", input_node)
    builder.add_node("classify_intent", classify_intent_node)
    builder.add_node("extract_create_fields", extract_create_fields_node)
    builder.add_node("validate_create", validate_create_node)
    builder.add_node("ask_missing_fields", ask_missing_fields_node)
    builder.add_node("summarize_create", summarize_create_node)
    builder.add_node("plan_read", plan_read_node)
    builder.add_node("resolve_update", resolve_update_node)
    builder.add_node("resolve_delete", resolve_delete_node)
    builder.add_node("prepare_confirmed_tool", prepare_confirmed_tool_node)
    builder.add_node("execute_mcp_tool", execute_mcp_tool_node)
    builder.add_node("format_response", format_response_node)
    builder.add_node("cancel_action", cancel_action_node)
    builder.add_node("general_help", general_help_node)
    builder.add_node("record_reply", record_assistant_reply_node)

    builder.add_edge(START, "input")
    builder.add_edge("input", "classify_intent")

    builder.add_conditional_edges(
        "classify_intent",
        route_by_intent,
        {
            "extract_create_fields": "extract_create_fields",
            "plan_read": "plan_read",
            "resolve_update": "resolve_update",
            "resolve_delete": "resolve_delete",
            "prepare_confirmed_tool": "prepare_confirmed_tool",
            "cancel_action": "cancel_action",
            "general_help": "general_help",
        },
    )

    # Create workflow
    builder.add_edge("extract_create_fields", "validate_create")
    builder.add_conditional_edges(
        "validate_create",
        route_create_validation,
        {
            "ask_missing_fields": "ask_missing_fields",
            "summarize_create": "summarize_create",
        },
    )
    builder.add_edge("ask_missing_fields", "record_reply")
    builder.add_edge("summarize_create", "record_reply")

    # Read workflow
    builder.add_edge("plan_read", "execute_mcp_tool")

    # Update & Delete confirmation prompts
    builder.add_edge("resolve_update", "record_reply")
    builder.add_edge("resolve_delete", "record_reply")

    # Confirmed write/delete execution
    builder.add_edge("prepare_confirmed_tool", "execute_mcp_tool")
    builder.add_edge("execute_mcp_tool", "format_response")

    # Endings
    builder.add_edge("format_response", END)
    builder.add_edge("record_reply", END)
    builder.add_edge("cancel_action", END)
    builder.add_edge("general_help", END)

    return builder.compile()


agent_graph = build_agent_graph()
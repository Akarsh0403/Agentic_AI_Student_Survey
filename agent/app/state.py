# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# Defines the typed LangGraph workflow state shared across nodes and persisted per chat session.
from typing import Any, Dict, List, Optional, TypedDict


class AgentState(TypedDict, total=False):
    session_id: str
    user_query: str
    messages: List[Dict[str, str]]
    intent: str
    active_flow: Optional[str]          # "create" | "update_select" | "delete_select" | None
    draft_survey: Dict[str, Any]
    missing_fields: List[str]
    target_survey_id: Optional[int]
    target_survey: Optional[Dict[str, Any]]
    candidate_surveys: List[Dict[str, Any]]
    pending_changes: Dict[str, Any]
    pending_action: Optional[str]       # "create" | "update" | "delete" | None
    confirmation: Optional[bool]
    selected_tool: Optional[str]
    selected_tool_args: Dict[str, Any]
    tool_outputs: Any
    tool_calls_log: List[Dict[str, Any]]
    final_response: str
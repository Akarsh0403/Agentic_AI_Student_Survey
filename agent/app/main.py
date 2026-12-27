# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# FastAPI microservice exposing POST /agent/query for the LangGraph Survey AI Assistant.
import os
import uuid
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .graph import agent_graph
from .state import AgentState

load_dotenv()

app = FastAPI(title="Student Survey LangGraph Agent", version="1.0.0")

origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple per-session workflow state store
SESSIONS: Dict[str, AgentState] = {}


class AgentQueryRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class AgentQueryResponse(BaseModel):
    session_id: str
    response: str
    intent: Optional[str] = None
    pending_action: Optional[str] = None
    tool_calls: List[Dict[str, Any]] = []


@app.get("/agent/health")
def health():
    return {
        "status": "ok",
        "llm_provider": os.getenv("LLM_PROVIDER", "gemini"),
        "mcp_server_url": os.getenv("MCP_SERVER_URL", "http://localhost:8000/mcp"),
    }


@app.post("/agent/query", response_model=AgentQueryResponse)
async def query_agent(payload: AgentQueryRequest):
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    session_id = payload.session_id or str(uuid.uuid4())
    prev_state: AgentState = SESSIONS.get(
        session_id,
        {
            "session_id": session_id,
            "messages": [],
            "draft_survey": {},
            "missing_fields": [],
            "pending_changes": {},
            "candidate_surveys": [],
            "pending_action": None,
            "active_flow": None,
        },
    )

    input_state: AgentState = {
        **prev_state,
        "session_id": session_id,
        "user_query": payload.message.strip(),
    }

    try:
        result_state = await agent_graph.ainvoke(input_state)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {exc}")

    SESSIONS[session_id] = result_state

    return AgentQueryResponse(
        session_id=session_id,
        response=result_state.get("final_response", ""),
        intent=result_state.get("intent"),
        pending_action=result_state.get("pending_action"),
        tool_calls=result_state.get("tool_calls_log", []),
    )


@app.post("/agent/reset/{session_id}")
def reset_session(session_id: str):
    SESSIONS.pop(session_id, None)
    return {"status": "reset", "session_id": session_id}
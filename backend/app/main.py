# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# FastAPI REST API exposing CRUD endpoints (/api/surveys) and mounted FastMCP server (/mcp).
import os
from contextlib import asynccontextmanager
from typing import List

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session

from .crud import (
    create_survey_record,
    delete_survey_record,
    get_survey_record,
    list_survey_records,
    update_survey_record,
)
from .database import get_session, init_db
from .mcp_server import mcp
from .models import SurveyCreate, SurveyRead, SurveyUpdate

mcp_app = mcp.http_app(path="/")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    async with mcp_app.lifespan(app):
        yield


app = FastAPI(title="Student Survey API + MCP", version="2.0.0", lifespan=lifespan)

origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/surveys", response_model=SurveyRead, status_code=status.HTTP_201_CREATED)
def create_survey(payload: SurveyCreate, session: Session = Depends(get_session)):
    return create_survey_record(session, payload)


@app.get("/api/surveys", response_model=List[SurveyRead])
def list_surveys(session: Session = Depends(get_session)):
    return list_survey_records(session)


@app.get("/api/surveys/{survey_id}", response_model=SurveyRead)
def get_survey(survey_id: int, session: Session = Depends(get_session)):
    survey = get_survey_record(session, survey_id)
    if not survey:
        raise HTTPException(status_code=404, detail=f"Survey {survey_id} not found")
    return survey


@app.put("/api/surveys/{survey_id}", response_model=SurveyRead)
def update_survey(survey_id: int, payload: SurveyUpdate, session: Session = Depends(get_session)):
    survey = update_survey_record(session, survey_id, payload)
    if not survey:
        raise HTTPException(status_code=404, detail=f"Survey {survey_id} not found")
    return survey


@app.delete("/api/surveys/{survey_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_survey(survey_id: int, session: Session = Depends(get_session)):
    deleted = delete_survey_record(session, survey_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Survey {survey_id} not found")


# Mount the FastMCP Streamable HTTP server at /mcp
app.mount("/mcp", mcp_app)
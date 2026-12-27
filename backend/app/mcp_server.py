# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# FastMCP tool server exposing Student Survey CRUD and search capabilities to AI agents.
from datetime import date
from typing import Any, Dict, List, Optional

from fastmcp import FastMCP
from pydantic import ValidationError
from sqlmodel import Session

from .crud import (
    create_survey_record,
    delete_survey_record,
    get_survey_record,
    list_survey_records,
    normalize_interest_source,
    normalize_liked_most,
    normalize_recommendation,
    search_survey_records,
    update_survey_record,
)
from .database import engine
from .models import SurveyCreate, SurveyUpdate

mcp = FastMCP(
    name="student-survey-mcp",
    instructions="MCP server providing CRUD and search tools for the GMU Student Survey database.",
)


@mcp.tool()
def create_survey(
    first_name: str,
    last_name: str,
    street_address: str,
    city: str,
    state: str,
    zip: str,
    telephone: str,
    email: str,
    survey_date: str,
    liked_most: List[str],
    interest_source: str,
    recommendation: str,
) -> Dict[str, Any]:
    """Create and persist a new student campus-visit survey record.

    Args:
        first_name: Student's first name.
        last_name: Student's last name.
        street_address: Street address.
        city: City name.
        state: State name or 2-letter abbreviation.
        zip: 5-digit or ZIP+4 postal code (e.g., 22030).
        telephone: Phone number (at least 7 characters).
        email: Valid email address.
        survey_date: Date of survey in YYYY-MM-DD format.
        liked_most: List of campus aspects liked (students, location, campus, atmosphere, dorm rooms, sports).
        interest_source: How the student became interested (friends, television, internet, other).
        recommendation: Likelihood of recommending (Very Likely, Likely, Unlikely).

    Returns:
        Structured JSON containing status and the created survey record (or validation error details).
    """
    try:
        payload = SurveyCreate(
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            street_address=street_address.strip(),
            city=city.strip(),
            state=state.strip(),
            zip=zip.strip(),
            telephone=telephone.strip(),
            email=email.strip(),
            survey_date=date.fromisoformat(survey_date.strip()),
            liked_most=normalize_liked_most(liked_most),
            interest_source=normalize_interest_source(interest_source),
            recommendation=normalize_recommendation(recommendation),
        )
    except (ValidationError, ValueError) as exc:
        return {"status": "error", "message": f"Validation failed: {exc}"}

    with Session(engine) as session:
        created = create_survey_record(session, payload)
        return {"status": "created", "survey": created.model_dump(mode="json")}


@mcp.tool()
def list_surveys() -> Dict[str, Any]:
    """Retrieve all student survey records currently stored in the database.

    Returns:
        Structured JSON containing status, total count, and the list of surveys.
    """
    with Session(engine) as session:
        surveys = list_survey_records(session)
        return {
            "status": "ok",
            "count": len(surveys),
            "surveys": [s.model_dump(mode="json") for s in surveys],
        }


@mcp.tool()
def get_survey_by_id(survey_id: int) -> Dict[str, Any]:
    """Retrieve a single student survey record by its numeric ID.

    Args:
        survey_id: The integer ID of the survey to retrieve.

    Returns:
        Structured JSON containing the survey record if found, or not_found status.
    """
    with Session(engine) as session:
        survey = get_survey_record(session, survey_id)
        if not survey:
            return {"status": "not_found", "message": f"Survey with ID {survey_id} was not found."}
        return {"status": "ok", "survey": survey.model_dump(mode="json")}


@mcp.tool()
def search_surveys(
    name: Optional[str] = None,
    liked_most: Optional[str] = None,
    interest_source: Optional[str] = None,
    recommendation: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
) -> Dict[str, Any]:
    """Search student surveys using optional filtering criteria.

    Args:
        name: Partial or full student name (first, last, or full name).
        liked_most: Campus aspect liked (students, location, campus, atmosphere, dorm rooms, sports).
        interest_source: Interest source (friends, television, internet, other).
        recommendation: Recommendation likelihood (Very Likely, Likely, Unlikely).
        date_from: Inclusive start survey date in YYYY-MM-DD format.
        date_to: Inclusive end survey date in YYYY-MM-DD format.
        city: Partial or full city name.
        state: State name or code.

    Returns:
        Structured JSON containing count and matching survey records.
    """
    try:
        parsed_from = date.fromisoformat(date_from.strip()) if date_from else None
        parsed_to = date.fromisoformat(date_to.strip()) if date_to else None
        with Session(engine) as session:
            matches = search_survey_records(
                session=session,
                name=name,
                liked_most=liked_most,
                interest_source=interest_source,
                recommendation=recommendation,
                date_from=parsed_from,
                date_to=parsed_to,
                city=city,
                state=state,
            )
    except ValueError as exc:
        return {"status": "error", "message": f"Invalid search filter: {exc}"}

    return {
        "status": "ok",
        "count": len(matches),
        "surveys": [s.model_dump(mode="json") for s in matches],
    }


@mcp.tool()
def update_survey(
    survey_id: int,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    street_address: Optional[str] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
    zip: Optional[str] = None,
    telephone: Optional[str] = None,
    email: Optional[str] = None,
    survey_date: Optional[str] = None,
    liked_most: Optional[List[str]] = None,
    interest_source: Optional[str] = None,
    recommendation: Optional[str] = None,
) -> Dict[str, Any]:
    """Update one or more fields of an existing student survey record.

    Args:
        survey_id: The integer ID of the survey to update.
        first_name: Optional new first name.
        last_name: Optional new last name.
        street_address: Optional new street address.
        city: Optional new city.
        state: Optional new state.
        zip: Optional new ZIP code.
        telephone: Optional new phone number.
        email: Optional new email address.
        survey_date: Optional new survey date (YYYY-MM-DD).
        liked_most: Optional replacement list of liked campus aspects.
        interest_source: Optional new interest source (friends, television, internet, other).
        recommendation: Optional new recommendation (Very Likely, Likely, Unlikely).

    Returns:
        Structured JSON containing updated status and updated survey record.
    """
    raw_updates: Dict[str, Any] = {}
    if first_name is not None:
        raw_updates["first_name"] = first_name.strip()
    if last_name is not None:
        raw_updates["last_name"] = last_name.strip()
    if street_address is not None:
        raw_updates["street_address"] = street_address.strip()
    if city is not None:
        raw_updates["city"] = city.strip()
    if state is not None:
        raw_updates["state"] = state.strip()
    if zip is not None:
        raw_updates["zip"] = zip.strip()
    if telephone is not None:
        raw_updates["telephone"] = telephone.strip()
    if email is not None:
        raw_updates["email"] = email.strip()
    if survey_date is not None:
        raw_updates["survey_date"] = date.fromisoformat(survey_date.strip())
    if liked_most is not None:
        raw_updates["liked_most"] = normalize_liked_most(liked_most)
    if interest_source is not None:
        raw_updates["interest_source"] = normalize_interest_source(interest_source)
    if recommendation is not None:
        raw_updates["recommendation"] = normalize_recommendation(recommendation)

    if not raw_updates:
        return {"status": "error", "message": "No fields provided to update."}

    try:
        payload = SurveyUpdate(**raw_updates)
    except (ValidationError, ValueError) as exc:
        return {"status": "error", "message": f"Validation failed: {exc}"}

    with Session(engine) as session:
        updated = update_survey_record(session, survey_id, payload)
        if not updated:
            return {"status": "not_found", "message": f"Survey with ID {survey_id} was not found."}
        return {"status": "updated", "survey": updated.model_dump(mode="json")}


@mcp.tool()
def delete_survey(survey_id: int) -> Dict[str, Any]:
    """Permanently delete a student survey record by its numeric ID.

    Args:
        survey_id: The integer ID of the survey to delete.

    Returns:
        Structured JSON confirming deletion along with the deleted survey summary.
    """
    with Session(engine) as session:
        deleted = delete_survey_record(session, survey_id)
        if not deleted:
            return {"status": "not_found", "message": f"Survey with ID {survey_id} was not found."}
        return {"status": "deleted", "deleted_survey": deleted.model_dump(mode="json")}
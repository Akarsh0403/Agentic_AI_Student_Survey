# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# Shared SQLModel CRUD and search operations reused by both FastAPI REST routes and FastMCP tools.
from datetime import date
from typing import List, Optional

from sqlmodel import Session, select

from .models import (
    LIKED_OPTIONS,
    InterestSource,
    Recommendation,
    Survey,
    SurveyCreate,
    SurveyRead,
    SurveyUpdate,
)

LIKED_ALIASES = {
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

RECOMMENDATION_MAP = {
    "very likely": Recommendation.very_likely,
    "likely": Recommendation.likely,
    "unlikely": Recommendation.unlikely,
}

INTEREST_MAP = {
    "friends": InterestSource.friends,
    "friend": InterestSource.friends,
    "television": InterestSource.television,
    "tv": InterestSource.television,
    "internet": InterestSource.internet,
    "web": InterestSource.internet,
    "online": InterestSource.internet,
    "other": InterestSource.other,
    "other things": InterestSource.other,
}


def normalize_liked_most(items: Optional[List[str]]) -> List[str]:
    if not items:
        return []
    normalized = []
    for item in items:
        key = item.strip().lower()
        mapped = LIKED_ALIASES.get(key, key)
        normalized.append(mapped)
    return list(dict.fromkeys(normalized))


def normalize_interest_source(val: Optional[str]) -> Optional[InterestSource]:
    if val is None or str(val).strip() == "":
        return None
    key = str(val).strip().lower()
    if key in INTEREST_MAP:
        return INTEREST_MAP[key]
    return InterestSource(key)


def normalize_recommendation(val: Optional[str]) -> Optional[Recommendation]:
    if val is None or str(val).strip() == "":
        return None
    key = str(val).strip().lower()
    if key in RECOMMENDATION_MAP:
        return RECOMMENDATION_MAP[key]
    return Recommendation(val)


def to_read(s: Survey) -> SurveyRead:
    data = s.model_dump()
    data["liked_most"] = [x for x in (s.liked_most or "").split(",") if x]
    return SurveyRead(**data)


def create_survey_record(session: Session, payload: SurveyCreate) -> SurveyRead:
    data = payload.model_dump()
    data["liked_most"] = ",".join(payload.liked_most)
    survey = Survey(**data)
    session.add(survey)
    session.commit()
    session.refresh(survey)
    return to_read(survey)


def list_survey_records(session: Session) -> List[SurveyRead]:
    rows = session.exec(select(Survey).order_by(Survey.id)).all()
    return [to_read(s) for s in rows]


def get_survey_record(session: Session, survey_id: int) -> Optional[SurveyRead]:
    survey = session.get(Survey, survey_id)
    return to_read(survey) if survey else None


def search_survey_records(
    session: Session,
    name: Optional[str] = None,
    liked_most: Optional[str] = None,
    interest_source: Optional[str] = None,
    recommendation: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
) -> List[SurveyRead]:
    rows = [to_read(s) for s in session.exec(select(Survey).order_by(Survey.id)).all()]
    results = []

    liked_filter = LIKED_ALIASES.get(liked_most.strip().lower(), liked_most.strip().lower()) if liked_most else None
    interest_filter = normalize_interest_source(interest_source).value if interest_source else None
    rec_filter = normalize_recommendation(recommendation).value if recommendation else None

    for r in rows:
        if name:
            full_name = f"{r.first_name} {r.last_name}".lower()
            if name.strip().lower() not in full_name:
                continue
        if liked_filter:
            if liked_filter not in [x.lower() for x in r.liked_most]:
                continue
        if interest_filter:
            if not r.interest_source or r.interest_source.value != interest_filter:
                continue
        if rec_filter:
            if not r.recommendation or r.recommendation.value != rec_filter:
                continue
        if date_from and r.survey_date < date_from:
            continue
        if date_to and r.survey_date > date_to:
            continue
        if city and city.strip().lower() not in r.city.lower():
            continue
        if state and state.strip().lower() != r.state.strip().lower():
            continue
        results.append(r)

    return results


def update_survey_record(session: Session, survey_id: int, payload: SurveyUpdate) -> Optional[SurveyRead]:
    survey = session.get(Survey, survey_id)
    if not survey:
        return None
    updates = payload.model_dump(exclude_unset=True)
    if "liked_most" in updates:
        updates["liked_most"] = ",".join(updates["liked_most"] or [])
    for key, value in updates.items():
        setattr(survey, key, value)
    session.add(survey)
    session.commit()
    session.refresh(survey)
    return to_read(survey)


def delete_survey_record(session: Session, survey_id: int) -> Optional[SurveyRead]:
    survey = session.get(Survey, survey_id)
    if not survey:
        return None
    deleted_snapshot = to_read(survey)
    session.delete(survey)
    session.commit()
    return deleted_snapshot
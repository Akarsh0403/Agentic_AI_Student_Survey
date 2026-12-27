# SWE 645 HW3 - Student Survey | Author: Akarsh Reddy Sattu
# SQLModel table and request/response schemas for a student campus-visit survey.
from datetime import date
from enum import Enum
from typing import List, Optional

from pydantic import EmailStr, field_validator
from sqlmodel import Field, SQLModel

LIKED_OPTIONS = {"students", "location", "campus", "atmosphere", "dorm rooms", "sports"}


class InterestSource(str, Enum):
    friends = "friends"
    television = "television"
    internet = "internet"
    other = "other"


class Recommendation(str, Enum):
    very_likely = "Very Likely"
    likely = "Likely"
    unlikely = "Unlikely"


class SurveyBase(SQLModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    street_address: str = Field(min_length=1, max_length=255)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=2, max_length=50)
    zip: str = Field(min_length=5, max_length=10, regex=r"^\d{5}(-\d{4})?$")
    telephone: str = Field(min_length=7, max_length=20)
    email: EmailStr = Field(max_length=255)
    survey_date: date
    interest_source: Optional[InterestSource] = Field(default=None, max_length=20)
    recommendation: Optional[Recommendation] = Field(default=None, max_length=20)


class Survey(SurveyBase, table=True):
    """DB row. liked_most is stored as a comma-separated string."""
    id: Optional[int] = Field(default=None, primary_key=True)
    liked_most: str = Field(default="", max_length=255)


def _validate_liked(v: Optional[List[str]]) -> Optional[List[str]]:
    if v is None:
        return v
    bad = [x for x in v if x not in LIKED_OPTIONS]
    if bad:
        raise ValueError(f"Invalid liked_most option(s): {bad}. Allowed: {sorted(LIKED_OPTIONS)}")
    return list(dict.fromkeys(v))  # dedupe, keep order


class SurveyCreate(SurveyBase):
    liked_most: List[str] = []

    _check = field_validator("liked_most")(_validate_liked)


class SurveyUpdate(SQLModel):
    """All fields optional for partial updates (PATCH-style PUT)."""
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    street_address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip: Optional[str] = Field(default=None, regex=r"^\d{5}(-\d{4})?$")
    telephone: Optional[str] = None
    email: Optional[EmailStr] = None
    survey_date: Optional[date] = None
    liked_most: Optional[List[str]] = None
    interest_source: Optional[InterestSource] = None
    recommendation: Optional[Recommendation] = None

    _check = field_validator("liked_most")(_validate_liked)


class SurveyRead(SurveyBase):
    id: int
    liked_most: List[str] = []

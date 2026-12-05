from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    description: str = Field(min_length=10, max_length=8000)
    research_field: str = Field(min_length=2, max_length=150)
    required_skills: str = Field(default="", max_length=2000)
    required_academic_level: Literal["any", "undergraduate", "masters", "phd", "postdoc"] = "any"
    min_cgpa: float | None = Field(default=None, ge=0.0, le=4.0)
    required_experience: str = Field(default="", max_length=2000)
    students_required: int = Field(default=1, ge=1, le=50)
    application_deadline: date | None = None
    institution: str = Field(default="", max_length=200)
    department: str = Field(default="", max_length=150)
    status: Literal["draft", "published", "closed", "completed"] = "draft"
    weekly_hours_expected: int = Field(default=10, ge=1, le=50)


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=250)
    description: str | None = Field(default=None, min_length=10, max_length=8000)
    research_field: str | None = Field(default=None, min_length=2, max_length=150)
    required_skills: str | None = Field(default=None, max_length=2000)
    required_academic_level: Literal["any", "undergraduate", "masters", "phd", "postdoc"] | None = None
    min_cgpa: float | None = Field(default=None, ge=0.0, le=4.0)
    required_experience: str | None = Field(default=None, max_length=2000)
    students_required: int | None = Field(default=None, ge=1, le=50)
    application_deadline: date | None = None
    institution: str | None = Field(default=None, max_length=200)
    department: str | None = Field(default=None, max_length=150)
    status: Literal["draft", "published", "closed", "completed"] | None = None
    weekly_hours_expected: int | None = Field(default=None, ge=1, le=50)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    researcher_id: int
    researcher_name: str = ""
    researcher_designation: str = ""
    title: str
    description: str
    research_field: str
    required_skills_text: str
    required_academic_level: str
    min_cgpa: float | None
    required_experience: str
    students_required: int
    application_deadline: date | None
    institution: str
    department: str
    status: str
    weekly_hours_expected: int
    skills: list[str] = Field(default_factory=list)
    application_count: int = 0
    created_at: datetime
    updated_at: datetime

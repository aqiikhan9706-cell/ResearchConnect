from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ApplicationCreate(BaseModel):
    project_id: int
    cover_letter: str = Field(default="", max_length=4000)


class ApplicationStatusUpdate(BaseModel):
    status: Literal["accepted", "rejected"]
    reviewer_notes: str = Field(default="", max_length=2000)


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    project_title: str = ""
    project_field: str = ""
    institution: str = ""
    student_id: int
    student_name: str = ""
    student_email: str = ""
    student_university: str = ""
    student_academic_level: str = ""
    student_cgpa: float | None = None
    cover_letter: str
    status: str
    reviewer_notes: str | None = None
    match_score_snapshot: float | None = None
    applied_at: datetime
    updated_at: datetime

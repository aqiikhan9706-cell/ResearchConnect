from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StudentProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    university: str = Field(default="", max_length=200)
    department: str = Field(default="", max_length=150)
    degree_program: str = Field(default="", max_length=150)
    academic_level: Literal["undergraduate", "masters", "phd", "postdoc"] = "undergraduate"
    cgpa: float | None = Field(default=None, ge=0.0, le=4.0)
    research_interests: str = Field(default="", max_length=4000)
    technical_skills: str = Field(default="", max_length=2000)
    programming_skills: str = Field(default="", max_length=2000)
    laboratory_skills: str = Field(default="", max_length=2000)
    previous_projects: str = Field(default="", max_length=5000)
    research_experience: str = Field(default="", max_length=5000)
    academic_biography: str = Field(default="", max_length=5000)
    availability_hours_per_week: int = Field(default=15, ge=1, le=60)
    is_available: bool = True


class StudentProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str
    email: str
    university: str
    department: str
    degree_program: str
    academic_level: str
    cgpa: float | None
    research_interests_text: str
    technical_skills_text: str
    programming_skills_text: str
    laboratory_skills_text: str
    previous_projects: str
    research_experience: str
    academic_biography: str
    availability_hours_per_week: int
    is_available: bool
    profile_completion: int
    skills: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ResearcherProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    institution: str = Field(default="", max_length=200)
    department: str = Field(default="", max_length=150)
    designation: str = Field(default="", max_length=120)
    research_specialization: str = Field(default="", max_length=250)
    research_interests: str = Field(default="", max_length=4000)
    technical_skills: str = Field(default="", max_length=2000)
    publications: str = Field(default="", max_length=6000)
    research_experience: str = Field(default="", max_length=5000)
    collaboration_preferences: str = Field(default="", max_length=3000)
    accepting_students: bool = True


class ResearcherProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str
    institution: str
    department: str
    designation: str
    research_specialization: str
    research_interests_text: str
    technical_skills_text: str
    publications: str
    research_experience: str
    collaboration_preferences: str
    accepting_students: bool
    profile_completion: int
    skills: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

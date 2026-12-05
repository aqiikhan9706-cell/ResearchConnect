from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AIAnalysisStructured(BaseModel):
    """Strict structured JSON schema validated for Gemini profile & project analysis."""

    summary: str = Field(min_length=1, max_length=2000)
    extracted_domains: list[str] = Field(default_factory=list, max_length=20)
    extracted_skills: list[str] = Field(default_factory=list, max_length=30)
    semantic_keywords: list[str] = Field(default_factory=list, max_length=30)
    strengths: list[str] = Field(default_factory=list, max_length=15)
    skill_gaps_or_suggestions: list[str] = Field(default_factory=list, max_length=15)
    academic_readiness_level: str = Field(default="intermediate", max_length=60)


class GeminiPairSemanticEval(BaseModel):
    """Strict structured JSON schema validated for Gemini semantic comparison."""

    semantic_field_similarity: float = Field(ge=0.0, le=100.0)
    semantic_interest_similarity: float = Field(ge=0.0, le=100.0)
    semantic_matched_skills: list[str] = Field(default_factory=list, max_length=25)
    missing_skills: list[str] = Field(default_factory=list, max_length=25)
    research_interest_compatibility: str = Field(default="", max_length=255)
    academic_compatibility: str = Field(default="", max_length=255)
    explanation: str = Field(min_length=1, max_length=2000)
    improvement_suggestions: list[str] = Field(default_factory=list, max_length=10)


class AIAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    entity_id: int
    summary: str
    extracted_domains: list[str]
    extracted_skills: list[str]
    semantic_keywords: list[str]
    strengths: list[str]
    skill_gaps_or_suggestions: list[str]
    academic_readiness_level: str
    source: str
    model_name: str | None
    analyzed_at: datetime
    updated_at: datetime


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    match_type: str
    student_id: int
    student_name: str = ""
    student_university: str = ""
    student_academic_level: str = ""
    project_id: int | None = None
    project_title: str = ""
    project_field: str = ""
    researcher_id: int | None = None
    researcher_name: str = ""
    researcher_institution: str = ""
    researcher_specialization: str = ""
    overall_score: float
    research_field_score: float
    skills_score: float
    interests_score: float
    academic_score: float
    availability_score: float
    eligibility_passed: bool
    eligibility_reasons: list[str]
    matching_skills: list[str]
    missing_skills: list[str]
    research_interest_compatibility: str
    academic_compatibility: str
    ai_explanation: str
    used_ai: bool
    fallback_label: str | None = None
    updated_at: datetime

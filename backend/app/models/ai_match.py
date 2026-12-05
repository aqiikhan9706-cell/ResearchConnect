from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AIProfileAnalysis(Base):
    """Structured AI semantic analysis stored in PostgreSQL for students, researchers, and projects."""

    __tablename__ = "ai_profile_analysis"
    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", name="uq_ai_analysis_entity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)  # student|researcher|project
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extracted_domains: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    extracted_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    semantic_keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    strengths: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    skill_gaps_or_suggestions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    academic_readiness_level: Mapped[str] = mapped_column(String(50), default="unspecified", nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="gemini", nullable=False)  # gemini|deterministic_fallback
    model_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    raw_structured_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Match(Base):
    """Hybrid deterministic + Gemini AI semantic match record."""

    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    match_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # student_project|student_researcher
    student_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    researcher_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("researcher_profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    research_field_score: Mapped[float] = mapped_column(Float, nullable=False)
    skills_score: Mapped[float] = mapped_column(Float, nullable=False)
    interests_score: Mapped[float] = mapped_column(Float, nullable=False)
    academic_score: Mapped[float] = mapped_column(Float, nullable=False)
    availability_score: Mapped[float] = mapped_column(Float, nullable=False)
    eligibility_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    eligibility_reasons: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    matching_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    research_interest_compatibility: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    academic_compatibility: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    ai_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    used_ai: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fallback_label: Mapped[str | None] = mapped_column(String(150), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    student: Mapped["StudentProfile"] = relationship(back_populates="matches")
    project: Mapped["ResearchProject | None"] = relationship(back_populates="matches")
    researcher: Mapped["ResearcherProfile | None"] = relationship(back_populates="matches")

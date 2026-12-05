from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Skill(Base):
    """Canonical skill catalog shared across students, researchers, and projects."""

    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    normalized_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), default="technical", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StudentSkill(Base):
    """Association between a student profile and a skill."""

    __tablename__ = "student_skills"
    __table_args__ = (
        UniqueConstraint("student_profile_id", "skill_id", "skill_type", name="uq_student_skill_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_type: Mapped[str] = mapped_column(String(30), default="technical", nullable=False)  # technical|programming|laboratory
    proficiency: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    student_profile: Mapped["StudentProfile"] = relationship(back_populates="skill_links")
    skill: Mapped["Skill"] = relationship()


class ResearcherSkill(Base):
    """Association between a researcher profile and a skill."""

    __tablename__ = "researcher_skills"
    __table_args__ = (
        UniqueConstraint("researcher_profile_id", "skill_id", name="uq_researcher_skill"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    researcher_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("researcher_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proficiency: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    researcher_profile: Mapped["ResearcherProfile"] = relationship(back_populates="skill_links")
    skill: Mapped["Skill"] = relationship()


class StudentInterest(Base):
    """Structured research interest tags for a student profile."""

    __tablename__ = "student_interests"
    __table_args__ = (
        UniqueConstraint("student_profile_id", "interest", name="uq_student_interest"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interest: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    student_profile: Mapped["StudentProfile"] = relationship(back_populates="interest_links")


class ProjectSkill(Base):
    """Required or preferred skills for a research project."""

    __tablename__ = "project_skills"
    __table_args__ = (
        UniqueConstraint("project_id", "skill_id", name="uq_project_skill"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    project: Mapped["ResearchProject"] = relationship(back_populates="skill_links")
    skill: Mapped["Skill"] = relationship()

from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class StudentProfile(Base):
    """Academic and technical profile for a university student."""

    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    university: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    department: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    degree_program: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    academic_level: Mapped[str] = mapped_column(String(50), default="undergraduate", nullable=False)
    cgpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    research_interests_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    technical_skills_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    programming_skills_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    laboratory_skills_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    previous_projects: Mapped[str] = mapped_column(Text, default="", nullable=False)
    research_experience: Mapped[str] = mapped_column(Text, default="", nullable=False)
    academic_biography: Mapped[str] = mapped_column(Text, default="", nullable=False)
    availability_hours_per_week: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    profile_completion: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="student_profile")
    skill_links: Mapped[list["StudentSkill"]] = relationship(
        back_populates="student_profile", cascade="all, delete-orphan"
    )
    interest_links: Mapped[list["StudentInterest"]] = relationship(
        back_populates="student_profile", cascade="all, delete-orphan"
    )
    applications: Mapped[list["ProjectApplication"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    matches: Mapped[list["Match"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )


class ResearcherProfile(Base):
    """Academic and lab profile for a researcher or professor."""

    __tablename__ = "researcher_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    institution: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    department: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    designation: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    research_specialization: Mapped[str] = mapped_column(String(250), default="", nullable=False)
    research_interests_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    technical_skills_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    publications: Mapped[str] = mapped_column(Text, default="", nullable=False)
    research_experience: Mapped[str] = mapped_column(Text, default="", nullable=False)
    collaboration_preferences: Mapped[str] = mapped_column(Text, default="", nullable=False)
    accepting_students: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    profile_completion: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="researcher_profile")
    skill_links: Mapped[list["ResearcherSkill"]] = relationship(
        back_populates="researcher_profile", cascade="all, delete-orphan"
    )
    projects: Mapped[list["ResearchProject"]] = relationship(
        back_populates="researcher", cascade="all, delete-orphan"
    )
    matches: Mapped[list["Match"]] = relationship(
        back_populates="researcher", cascade="all, delete-orphan"
    )

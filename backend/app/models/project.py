from datetime import date, datetime
from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ResearchProject(Base):
    """Research project posted by a researcher or professor."""

    __tablename__ = "research_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    researcher_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("researcher_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    research_field: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    required_skills_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    required_academic_level: Mapped[str] = mapped_column(String(50), default="any", nullable=False)
    min_cgpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    required_experience: Mapped[str] = mapped_column(Text, default="", nullable=False)
    students_required: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    application_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    institution: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    department: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)
    weekly_hours_expected: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    researcher: Mapped["ResearcherProfile"] = relationship(back_populates="projects")
    skill_links: Mapped[list["ProjectSkill"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    applications: Mapped[list["ProjectApplication"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    matches: Mapped[list["Match"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )

import re
from sqlalchemy.orm import Session

from app.models.profile import ResearcherProfile, StudentProfile
from app.models.project import ResearchProject
from app.models.skill import (
    ProjectSkill,
    ResearcherSkill,
    Skill,
    StudentInterest,
    StudentSkill,
)


def parse_csv_items(raw: str | None) -> list[str]:
    """Split comma/semicolon/newline separated strings into unique clean items."""
    if not raw:
        return []
    parts = re.split(r"[,;\n]+", raw)
    seen: set[str] = set()
    cleaned: list[str] = []
    for part in parts:
        item = " ".join(part.strip().split())
        if not item:
            continue
        key = item.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(item[:120])
    return cleaned


def get_or_create_skill(db: Session, name: str, category: str = "technical") -> Skill:
    """Return an existing canonical Skill or create a new one."""
    norm = " ".join(name.strip().split()).lower()
    skill = db.query(Skill).filter(Skill.normalized_name == norm).first()
    if skill is None:
        skill = Skill(name=name.strip()[:120], normalized_name=norm[:120], category=category)
        db.add(skill)
        db.flush()
    return skill


def sync_student_skills_and_interests(db: Session, profile: StudentProfile) -> None:
    """Synchronize normalized student_skills and student_interests tables from profile text fields."""
    db.query(StudentSkill).filter(StudentSkill.student_profile_id == profile.id).delete()
    db.query(StudentInterest).filter(StudentInterest.student_profile_id == profile.id).delete()
    db.flush()

    buckets = [
        ("technical", profile.technical_skills_text),
        ("programming", profile.programming_skills_text),
        ("laboratory", profile.laboratory_skills_text),
    ]
    for skill_type, text in buckets:
        for item in parse_csv_items(text):
            skill = get_or_create_skill(db, item, category=skill_type)
            db.add(
                StudentSkill(
                    student_profile_id=profile.id,
                    skill_id=skill.id,
                    skill_type=skill_type,
                )
            )

    for interest in parse_csv_items(profile.research_interests_text):
        db.add(
            StudentInterest(
                student_profile_id=profile.id,
                interest=interest[:150],
            )
        )


def sync_researcher_skills(db: Session, profile: ResearcherProfile) -> None:
    """Synchronize normalized researcher_skills table from researcher technical skills."""
    db.query(ResearcherSkill).filter(ResearcherSkill.researcher_profile_id == profile.id).delete()
    db.flush()

    for item in parse_csv_items(profile.technical_skills_text):
        skill = get_or_create_skill(db, item, category="technical")
        db.add(
            ResearcherSkill(
                researcher_profile_id=profile.id,
                skill_id=skill.id,
            )
        )


def sync_project_skills(db: Session, project: ResearchProject) -> None:
    """Synchronize normalized project_skills table from project required skills."""
    db.query(ProjectSkill).filter(ProjectSkill.project_id == project.id).delete()
    db.flush()

    for item in parse_csv_items(project.required_skills_text):
        skill = get_or_create_skill(db, item, category="technical")
        db.add(
            ProjectSkill(
                project_id=project.id,
                skill_id=skill.id,
                is_mandatory=True,
            )
        )


def compute_student_completion(profile: StudentProfile) -> int:
    """Calculate profile completion percentage (0-100) for a student."""
    fields = [
        bool((profile.full_name or "").strip()),
        bool((profile.university or "").strip()),
        bool((profile.department or "").strip()),
        bool((profile.degree_program or "").strip()),
        bool((profile.academic_level or "").strip()),
        bool((profile.research_interests_text or "").strip()),
        bool(
            (profile.technical_skills_text or "").strip()
            or (profile.programming_skills_text or "").strip()
            or (profile.laboratory_skills_text or "").strip()
        ),
        bool((profile.previous_projects or "").strip()),
        bool((profile.research_experience or "").strip()),
        bool((profile.academic_biography or "").strip()),
    ]
    return int(round((sum(fields) / len(fields)) * 100))


def compute_researcher_completion(profile: ResearcherProfile) -> int:
    """Calculate profile completion percentage (0-100) for a researcher."""
    fields = [
        bool((profile.full_name or "").strip()),
        bool((profile.institution or "").strip()),
        bool((profile.department or "").strip()),
        bool((profile.designation or "").strip()),
        bool((profile.research_specialization or "").strip()),
        bool((profile.research_interests_text or "").strip()),
        bool((profile.technical_skills_text or "").strip()),
        bool((profile.publications or "").strip()),
        bool((profile.research_experience or "").strip()),
        bool((profile.collaboration_preferences or "").strip()),
    ]
    return int(round((sum(fields) / len(fields)) * 100))

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_researcher_profile,
    get_current_student_profile,
    get_current_user,
    require_roles,
)
from app.database import get_db
from app.models.profile import ResearcherProfile, StudentProfile
from app.models.user import User
from app.schemas.profile import (
    ResearcherProfileOut,
    ResearcherProfileUpdate,
    StudentProfileOut,
    StudentProfileUpdate,
)
from app.services.profile_service import (
    compute_researcher_completion,
    compute_student_completion,
    parse_csv_items,
    sync_researcher_skills,
    sync_student_skills_and_interests,
)

router = APIRouter(prefix="/api/profiles", tags=["Profiles"])


def _serialize_student(profile: StudentProfile) -> StudentProfileOut:
    skills = parse_csv_items(
        ", ".join(
            filter(
                None,
                [
                    profile.technical_skills_text,
                    profile.programming_skills_text,
                    profile.laboratory_skills_text,
                ],
            )
        )
    )
    interests = parse_csv_items(profile.research_interests_text)
    data = StudentProfileOut.model_validate(profile)
    data.skills = skills
    data.interests = interests
    return data


def _serialize_researcher(profile: ResearcherProfile) -> ResearcherProfileOut:
    data = ResearcherProfileOut.model_validate(profile)
    data.skills = parse_csv_items(profile.technical_skills_text)
    return data


@router.get("/student/me", response_model=StudentProfileOut)
def get_my_student_profile(
    profile: StudentProfile = Depends(get_current_student_profile),
) -> StudentProfileOut:
    """Get the authenticated student's profile."""
    return _serialize_student(profile)


@router.put("/student/me", response_model=StudentProfileOut)
def update_my_student_profile(
    payload: StudentProfileUpdate,
    profile: StudentProfile = Depends(get_current_student_profile),
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    """Update the authenticated student's academic profile and normalized skill/interest links."""
    profile.full_name = payload.full_name.strip()
    profile.email = payload.email.strip().lower()
    profile.university = payload.university.strip()
    profile.department = payload.department.strip()
    profile.degree_program = payload.degree_program.strip()
    profile.academic_level = payload.academic_level
    profile.cgpa = payload.cgpa
    profile.research_interests_text = payload.research_interests.strip()
    profile.technical_skills_text = payload.technical_skills.strip()
    profile.programming_skills_text = payload.programming_skills.strip()
    profile.laboratory_skills_text = payload.laboratory_skills.strip()
    profile.previous_projects = payload.previous_projects.strip()
    profile.research_experience = payload.research_experience.strip()
    profile.academic_biography = payload.academic_biography.strip()
    profile.availability_hours_per_week = payload.availability_hours_per_week
    profile.is_available = payload.is_available
    profile.profile_completion = compute_student_completion(profile)

    if profile.user:
        profile.user.full_name = profile.full_name

    sync_student_skills_and_interests(db, profile)
    db.commit()
    db.refresh(profile)
    return _serialize_student(profile)


@router.get("/researcher/me", response_model=ResearcherProfileOut)
def get_my_researcher_profile(
    profile: ResearcherProfile = Depends(get_current_researcher_profile),
) -> ResearcherProfileOut:
    """Get the authenticated researcher's profile."""
    return _serialize_researcher(profile)


@router.put("/researcher/me", response_model=ResearcherProfileOut)
def update_my_researcher_profile(
    payload: ResearcherProfileUpdate,
    profile: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> ResearcherProfileOut:
    """Update the authenticated researcher's profile and normalized skill links."""
    profile.full_name = payload.full_name.strip()
    profile.institution = payload.institution.strip()
    profile.department = payload.department.strip()
    profile.designation = payload.designation.strip()
    profile.research_specialization = payload.research_specialization.strip()
    profile.research_interests_text = payload.research_interests.strip()
    profile.technical_skills_text = payload.technical_skills.strip()
    profile.publications = payload.publications.strip()
    profile.research_experience = payload.research_experience.strip()
    profile.collaboration_preferences = payload.collaboration_preferences.strip()
    profile.accepting_students = payload.accepting_students
    profile.profile_completion = compute_researcher_completion(profile)

    if profile.user:
        profile.user.full_name = profile.full_name

    sync_researcher_skills(db, profile)
    db.commit()
    db.refresh(profile)
    return _serialize_researcher(profile)


@router.get("/researchers", response_model=list[ResearcherProfileOut])
def list_researchers(
    q: str = Query(default="", max_length=120),
    department: str = Query(default="", max_length=120),
    institution: str = Query(default="", max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ResearcherProfileOut]:
    """Browse and search researcher/professor profiles."""
    query = db.query(ResearcherProfile)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                ResearcherProfile.full_name.ilike(like),
                ResearcherProfile.research_specialization.ilike(like),
                ResearcherProfile.research_interests_text.ilike(like),
                ResearcherProfile.technical_skills_text.ilike(like),
            )
        )
    if department.strip():
        query = query.filter(ResearcherProfile.department.ilike(f"%{department.strip()}%"))
    if institution.strip():
        query = query.filter(ResearcherProfile.institution.ilike(f"%{institution.strip()}%"))

    profiles = query.order_by(ResearcherProfile.updated_at.desc()).limit(50).all()
    return [_serialize_researcher(p) for p in profiles]


@router.get("/researchers/{researcher_id}", response_model=ResearcherProfileOut)
def get_researcher_by_id(
    researcher_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResearcherProfileOut:
    """View a public researcher profile."""
    profile = db.get(ResearcherProfile, researcher_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Researcher not found.")
    return _serialize_researcher(profile)


@router.get("/students/{student_id}", response_model=StudentProfileOut)
def get_student_by_id(
    student_id: int,
    current_user: User = Depends(require_roles("researcher", "admin", "student")),
    db: Session = Depends(get_db),
) -> StudentProfileOut:
    """View a student profile (students can only view their own; researchers/admins can view applicants/candidates)."""
    profile = db.get(StudentProfile, student_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    if current_user.role == "student" and profile.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view other student profiles.")
    return _serialize_student(profile)

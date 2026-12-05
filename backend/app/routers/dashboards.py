from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.core.dependencies import (
    get_current_researcher_profile,
    get_current_student_profile,
    require_roles,
)
from app.database import get_db
from app.models.ai_match import AIProfileAnalysis, Match
from app.models.application import ProjectApplication
from app.models.notification import Notification
from app.models.profile import ResearcherProfile, StudentProfile
from app.models.project import ResearchProject
from app.models.user import User
from app.routers.ai_matching import serialize_match
from app.routers.applications import serialize_application
from app.routers.profiles import _serialize_researcher, _serialize_student
from app.routers.projects import serialize_project
from app.schemas.ai_match import AIAnalysisOut
from app.schemas.auth import UserOut
from app.schemas.notification import NotificationOut

router = APIRouter(prefix="/api/dashboards", tags=["Dashboards"])


@router.get("/student")
def student_dashboard(
    student: StudentProfile = Depends(get_current_student_profile),
    db: Session = Depends(get_db),
) -> dict:
    """Return aggregated analytics, matches, applications, and notifications for the student dashboard."""
    ai_analysis = (
        db.query(AIProfileAnalysis)
        .filter(
            AIProfileAnalysis.entity_type == "student",
            AIProfileAnalysis.entity_id == student.id,
        )
        .first()
    )
    project_matches = (
        db.query(Match)
        .filter(Match.student_id == student.id, Match.match_type == "student_project")
        .order_by(Match.overall_score.desc())
        .limit(10)
        .all()
    )
    researcher_matches = (
        db.query(Match)
        .filter(Match.student_id == student.id, Match.match_type == "student_researcher")
        .order_by(Match.overall_score.desc())
        .limit(10)
        .all()
    )
    applications = (
        db.query(ProjectApplication)
        .filter(ProjectApplication.student_id == student.id)
        .order_by(ProjectApplication.applied_at.desc())
        .limit(10)
        .all()
    )
    notifications = (
        db.query(Notification)
        .filter(Notification.user_id == student.user_id)
        .order_by(Notification.created_at.desc())
        .limit(10)
        .all()
    )
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == student.user_id, Notification.is_read.is_(False))
        .count()
    )

    return {
        "profile": _serialize_student(student),
        "profile_completion": student.profile_completion,
        "gemini_configured": settings.is_gemini_configured,
        "ai_analysis": AIAnalysisOut.model_validate(ai_analysis) if ai_analysis else None,
        "recommended_projects": [serialize_match(m) for m in project_matches],
        "recommended_researchers": [serialize_match(m) for m in researcher_matches],
        "recent_applications": [serialize_application(a) for a in applications],
        "notifications": [NotificationOut.model_validate(n) for n in notifications],
        "unread_notifications": unread_count,
    }


@router.get("/researcher")
def researcher_dashboard(
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> dict:
    """Return profile info, projects, candidate recommendations, and applications for researchers."""
    ai_analysis = (
        db.query(AIProfileAnalysis)
        .filter(
            AIProfileAnalysis.entity_type == "researcher",
            AIProfileAnalysis.entity_id == researcher.id,
        )
        .first()
    )
    projects = (
        db.query(ResearchProject)
        .filter(ResearchProject.researcher_id == researcher.id)
        .order_by(ResearchProject.updated_at.desc())
        .all()
    )
    student_matches = (
        db.query(Match)
        .filter(Match.researcher_id == researcher.id)
        .order_by(Match.overall_score.desc())
        .limit(15)
        .all()
    )
    applications = (
        db.query(ProjectApplication)
        .join(ResearchProject, ProjectApplication.project_id == ResearchProject.id)
        .filter(ResearchProject.researcher_id == researcher.id)
        .order_by(ProjectApplication.applied_at.desc())
        .limit(20)
        .all()
    )
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == researcher.user_id, Notification.is_read.is_(False))
        .count()
    )

    return {
        "profile": _serialize_researcher(researcher),
        "profile_completion": researcher.profile_completion,
        "gemini_configured": settings.is_gemini_configured,
        "ai_analysis": AIAnalysisOut.model_validate(ai_analysis) if ai_analysis else None,
        "projects": [serialize_project(p) for p in projects],
        "published_count": sum(1 for p in projects if p.status == "published"),
        "recommended_students": [serialize_match(m) for m in student_matches],
        "received_applications": [serialize_application(a) for a in applications],
        "unread_notifications": unread_count,
    }


@router.get("/admin")
def admin_dashboard(
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict:
    """Administrator overview for user and project management."""
    users = db.query(User).order_by(User.created_at.desc()).all()
    projects = db.query(ResearchProject).order_by(ResearchProject.created_at.desc()).all()
    applications_count = db.query(ProjectApplication).count()
    analyses_count = db.query(AIProfileAnalysis).count()
    matches_count = db.query(Match).count()

    return {
        "stats": {
            "total_users": len(users),
            "students": sum(1 for u in users if u.role == "student"),
            "researchers": sum(1 for u in users if u.role == "researcher"),
            "admins": sum(1 for u in users if u.role == "admin"),
            "total_projects": len(projects),
            "published_projects": sum(1 for p in projects if p.status == "published"),
            "total_applications": applications_count,
            "ai_analyses": analyses_count,
            "matches_computed": matches_count,
        },
        "users": [UserOut.model_validate(u) for u in users],
        "projects": [serialize_project(p) for p in projects],
    }


@router.patch("/admin/users/{user_id}/toggle-active", response_model=UserOut)
def admin_toggle_user_active(
    user_id: int,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    """Activate or deactivate a non-admin user account."""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.id == admin_user.id or target.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate administrator accounts.",
        )
    target.is_active = not target.is_active
    db.commit()
    db.refresh(target)
    return UserOut.model_validate(target)


@router.delete("/admin/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_project(
    project_id: int,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> None:
    """Admin moderation removal of a research project."""
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    db.delete(project)
    db.commit()

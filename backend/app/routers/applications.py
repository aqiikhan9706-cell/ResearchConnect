from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_researcher_profile,
    get_current_student_profile,
)
from app.database import get_db
from app.models.ai_match import Match
from app.models.application import ProjectApplication
from app.models.profile import ResearcherProfile, StudentProfile
from app.models.project import ResearchProject
from app.schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationStatusUpdate,
)
from app.services.email_service import create_notification, send_notification_email
from app.services.matching_service import compute_student_project_match

router = APIRouter(prefix="/api/applications", tags=["Applications"])


def serialize_application(app_row: ProjectApplication) -> ApplicationOut:
    project = app_row.project
    student = app_row.student
    return ApplicationOut(
        id=app_row.id,
        project_id=app_row.project_id,
        project_title=project.title if project else "",
        project_field=project.research_field if project else "",
        institution=project.institution if project else "",
        student_id=app_row.student_id,
        student_name=student.full_name if student else "",
        student_email=student.email if student else "",
        student_university=student.university if student else "",
        student_academic_level=student.academic_level if student else "",
        student_cgpa=student.cgpa if student else None,
        cover_letter=app_row.cover_letter,
        status=app_row.status,
        reviewer_notes=app_row.reviewer_notes,
        match_score_snapshot=app_row.match_score_snapshot,
        applied_at=app_row.applied_at,
        updated_at=app_row.updated_at,
    )


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def apply_to_project(
    payload: ApplicationCreate,
    student: StudentProfile = Depends(get_current_student_profile),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    """Submit a student application to a published research project (prevents duplicates)."""
    project = db.get(ResearchProject, payload.project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research project not found.")
    if project.status != "published":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Applications are only accepted for published projects.",
        )

    existing = (
        db.query(ProjectApplication)
        .filter(
            ProjectApplication.project_id == project.id,
            ProjectApplication.student_id == student.id,
        )
        .first()
    )
    if existing is not None:
        if existing.status == "withdrawn":
            existing.status = "pending"
            existing.cover_letter = payload.cover_letter.strip()
            db.commit()
            db.refresh(existing)
            return serialize_application(existing)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already applied to this research project.",
        )

    match = (
        db.query(Match)
        .filter(
            Match.match_type == "student_project",
            Match.student_id == student.id,
            Match.project_id == project.id,
        )
        .first()
    )
    if match is None:
        match = compute_student_project_match(db, student, project, use_gemini=False)

    application = ProjectApplication(
        project_id=project.id,
        student_id=student.id,
        cover_letter=payload.cover_letter.strip(),
        status="pending",
        match_score_snapshot=match.overall_score,
    )
    db.add(application)
    db.commit()
    db.refresh(application)

    if project.researcher and project.researcher.user:
        res_user = project.researcher.user
        create_notification(
            db,
            user_id=res_user.id,
            title=f"New Application: {project.title}",
            message=f"{student.full_name} ({student.university or 'Student'}) applied with a {match.overall_score}% match score.",
            notification_type="application",
            link_url="/researcher/dashboard.html",
            dedupe_key=f"app_created_{application.id}",
        )
        send_notification_email(
            db,
            res_user,
            subject=f"New Research Application for '{project.title}'",
            body_text=(
                f"Hello {project.researcher.full_name},\n\n"
                f"{student.full_name} has applied to your project '{project.title}'.\n"
                f"Match score: {match.overall_score}%.\n"
            ),
            event_type="application",
            dedupe_key=f"email_app_created_{application.id}",
        )

    return serialize_application(application)


@router.get("/student", response_model=list[ApplicationOut])
def list_my_applications(
    student: StudentProfile = Depends(get_current_student_profile),
    db: Session = Depends(get_db),
) -> list[ApplicationOut]:
    """View all applications submitted by the authenticated student."""
    apps = (
        db.query(ProjectApplication)
        .filter(ProjectApplication.student_id == student.id)
        .order_by(ProjectApplication.applied_at.desc())
        .all()
    )
    return [serialize_application(a) for a in apps]


@router.post("/{application_id}/withdraw", response_model=ApplicationOut)
def withdraw_application(
    application_id: int,
    student: StudentProfile = Depends(get_current_student_profile),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    """Withdraw a student's pending application."""
    app_row = db.get(ProjectApplication, application_id)
    if app_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    if app_row.student_id != student.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to withdraw this application.")
    if app_row.status not in {"pending"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot withdraw application in '{app_row.status}' status.",
        )

    app_row.status = "withdrawn"
    db.commit()
    db.refresh(app_row)
    return serialize_application(app_row)


@router.get("/researcher", response_model=list[ApplicationOut])
def list_researcher_applicants(
    project_id: int | None = Query(default=None),
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> list[ApplicationOut]:
    """View applicants for projects owned by the authenticated researcher."""
    query = (
        db.query(ProjectApplication)
        .join(ResearchProject, ProjectApplication.project_id == ResearchProject.id)
        .filter(ResearchProject.researcher_id == researcher.id)
    )
    if project_id is not None:
        query = query.filter(ProjectApplication.project_id == project_id)
    apps = query.order_by(ProjectApplication.applied_at.desc()).all()
    return [serialize_application(a) for a in apps]


@router.patch("/{application_id}/status", response_model=ApplicationOut)
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    """Accept or reject an application for the researcher's project."""
    app_row = db.get(ProjectApplication, application_id)
    if app_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    if app_row.project is None or app_row.project.researcher_id != researcher.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only review applications for your own projects.",
        )
    if app_row.status == "withdrawn":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot review a withdrawn application.",
        )

    app_row.status = payload.status
    app_row.reviewer_notes = payload.reviewer_notes.strip()
    db.commit()
    db.refresh(app_row)

    if app_row.student and app_row.student.user:
        stu_user = app_row.student.user
        create_notification(
            db,
            user_id=stu_user.id,
            title=f"Application {payload.status.title()}: {app_row.project.title}",
            message=(
                f"Your application to '{app_row.project.title}' was {payload.status}."
                + (f" Notes: {app_row.reviewer_notes}" if app_row.reviewer_notes else "")
            ),
            notification_type="status_update",
            link_url="/student/dashboard.html",
            dedupe_key=f"app_status_{app_row.id}_{payload.status}",
        )
        send_notification_email(
            db,
            stu_user,
            subject=f"Application Update ({payload.status.title()}): {app_row.project.title}",
            body_text=(
                f"Hello {app_row.student.full_name},\n\n"
                f"Your application for '{app_row.project.title}' has been {payload.status}.\n"
                f"{'Reviewer notes: ' + app_row.reviewer_notes if app_row.reviewer_notes else ''}\n"
            ),
            event_type="status_update",
            dedupe_key=f"email_app_status_{app_row.id}_{payload.status}",
        )

    return serialize_application(app_row)

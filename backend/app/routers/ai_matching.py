from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_researcher_profile,
    get_current_student_profile,
    get_current_user,
)
from app.core.rate_limit import limiter
from app.database import get_db
from app.models.ai_match import AIProfileAnalysis, Match
from app.models.profile import ResearcherProfile, StudentProfile
from app.models.project import ResearchProject
from app.models.user import User
from app.schemas.ai_match import AIAnalysisOut, MatchOut
from app.services.email_service import create_notification, send_notification_email
from app.services.gemini_service import (
    analyze_project,
    analyze_researcher_profile,
    analyze_student_profile,
)
from app.services.matching_service import (
    compute_student_project_match,
    compute_student_researcher_match,
)

router = APIRouter(prefix="/api", tags=["AI & Matching"])


def serialize_match(match: Match) -> MatchOut:
    student = match.student
    project = match.project
    researcher = match.researcher or (project.researcher if project else None)
    return MatchOut(
        id=match.id,
        match_type=match.match_type,
        student_id=match.student_id,
        student_name=student.full_name if student else "",
        student_university=student.university if student else "",
        student_academic_level=student.academic_level if student else "",
        project_id=match.project_id,
        project_title=project.title if project else "",
        project_field=project.research_field if project else "",
        researcher_id=researcher.id if researcher else match.researcher_id,
        researcher_name=researcher.full_name if researcher else "",
        researcher_institution=researcher.institution if researcher else "",
        researcher_specialization=researcher.research_specialization if researcher else "",
        overall_score=match.overall_score,
        research_field_score=match.research_field_score,
        skills_score=match.skills_score,
        interests_score=match.interests_score,
        academic_score=match.academic_score,
        availability_score=match.availability_score,
        eligibility_passed=match.eligibility_passed,
        eligibility_reasons=match.eligibility_reasons or [],
        matching_skills=match.matching_skills or [],
        missing_skills=match.missing_skills or [],
        research_interest_compatibility=match.research_interest_compatibility,
        academic_compatibility=match.academic_compatibility,
        ai_explanation=match.ai_explanation,
        used_ai=match.used_ai,
        fallback_label=match.fallback_label,
        updated_at=match.updated_at,
    )


@router.post("/ai/analyze/student", response_model=AIAnalysisOut)
@limiter.limit("15/minute")
def run_student_ai_analysis(
    request: Request,
    student: StudentProfile = Depends(get_current_student_profile),
    db: Session = Depends(get_db),
) -> AIAnalysisOut:
    """Run Gemini AI (or deterministic fallback) analysis on the current student's profile."""
    record = analyze_student_profile(db, student)
    return AIAnalysisOut.model_validate(record)


@router.post("/ai/analyze/researcher", response_model=AIAnalysisOut)
@limiter.limit("15/minute")
def run_researcher_ai_analysis(
    request: Request,
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> AIAnalysisOut:
    """Run Gemini AI (or deterministic fallback) analysis on the current researcher's profile."""
    record = analyze_researcher_profile(db, researcher)
    return AIAnalysisOut.model_validate(record)


@router.post("/ai/analyze/project/{project_id}", response_model=AIAnalysisOut)
@limiter.limit("15/minute")
def run_project_ai_analysis(
    request: Request,
    project_id: int,
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> AIAnalysisOut:
    """Run Gemini AI (or deterministic fallback) analysis on a researcher's project."""
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if project.researcher_id != researcher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to analyze this project.")
    record = analyze_project(db, project)
    return AIAnalysisOut.model_validate(record)


@router.get("/ai/analysis/{entity_type}/{entity_id}", response_model=AIAnalysisOut | None)
def get_ai_analysis(
    entity_type: str,
    entity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AIAnalysisOut | None:
    """Fetch stored AI profile or project analysis."""
    if entity_type not in {"student", "researcher", "project"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid entity_type.")
    record = (
        db.query(AIProfileAnalysis)
        .filter(
            AIProfileAnalysis.entity_type == entity_type,
            AIProfileAnalysis.entity_id == entity_id,
        )
        .first()
    )
    if record is None:
        return None
    return AIAnalysisOut.model_validate(record)


@router.post("/matches/student/refresh", response_model=list[MatchOut])
@limiter.limit("10/minute")
def refresh_student_matches(
    request: Request,
    use_gemini: bool = Query(default=True),
    student: StudentProfile = Depends(get_current_student_profile),
    db: Session = Depends(get_db),
) -> list[MatchOut]:
    """Compute hybrid AI + deterministic matches for the current student against projects & researchers."""
    published_projects = (
        db.query(ResearchProject).filter(ResearchProject.status == "published").all()
    )
    researchers = (
        db.query(ResearcherProfile).filter(ResearcherProfile.accepting_students.is_(True)).all()
    )

    results: list[Match] = []
    for proj in published_projects:
        match = compute_student_project_match(db, student, proj, use_gemini=use_gemini)
        results.append(match)
        if match.overall_score >= 60.0 and match.eligibility_passed:
            create_notification(
                db,
                user_id=student.user_id,
                title=f"Strong Project Match ({match.overall_score}%): {proj.title}",
                message=match.ai_explanation[:300],
                notification_type="match",
                link_url="/student/dashboard.html",
                dedupe_key=f"stu_proj_match_{student.id}_{proj.id}",
            )
            if student.user:
                send_notification_email(
                    db,
                    student.user,
                    subject=f"ResearchConnect AI Match ({match.overall_score}%): {proj.title}",
                    body_text=(
                        f"Hello {student.full_name},\n\n"
                        f"You matched with '{proj.title}' ({match.overall_score}% compatibility).\n"
                        f"Summary: {match.ai_explanation}\n"
                    ),
                    event_type="match",
                    dedupe_key=f"email_stu_proj_match_{student.id}_{proj.id}",
                )

    for res in researchers:
        results.append(compute_student_researcher_match(db, student, res, use_gemini=use_gemini))

    results.sort(key=lambda m: m.overall_score, reverse=True)
    return [serialize_match(m) for m in results]


@router.get("/matches/student", response_model=list[MatchOut])
def get_student_matches(
    match_type: str = Query(default="all"),
    student: StudentProfile = Depends(get_current_student_profile),
    db: Session = Depends(get_db),
) -> list[MatchOut]:
    """Retrieve stored match recommendations for the current student."""
    query = db.query(Match).filter(Match.student_id == student.id)
    if match_type in {"student_project", "student_researcher"}:
        query = query.filter(Match.match_type == match_type)
    matches = query.order_by(Match.overall_score.desc()).all()
    return [serialize_match(m) for m in matches]


@router.post("/matches/researcher/refresh", response_model=list[MatchOut])
@limiter.limit("10/minute")
def refresh_researcher_matches(
    request: Request,
    use_gemini: bool = Query(default=True),
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> list[MatchOut]:
    """Compute hybrid matches between available students and the researcher's projects & profile."""
    students = db.query(StudentProfile).filter(StudentProfile.is_available.is_(True)).all()
    projects = (
        db.query(ResearchProject)
        .filter(
            ResearchProject.researcher_id == researcher.id,
            ResearchProject.status == "published",
        )
        .all()
    )

    results: list[Match] = []
    for stu in students:
        if projects:
            for proj in projects:
                match = compute_student_project_match(db, stu, proj, use_gemini=use_gemini)
                results.append(match)
                if match.overall_score >= 60.0 and match.eligibility_passed:
                    create_notification(
                        db,
                        user_id=researcher.user_id,
                        title=f"Candidate Match ({match.overall_score}%): {stu.full_name}",
                        message=f"Matched for '{proj.title}': {match.ai_explanation[:250]}",
                        notification_type="match",
                        link_url="/researcher/dashboard.html",
                        dedupe_key=f"res_proj_match_{researcher.id}_{proj.id}_{stu.id}",
                    )
        else:
            results.append(compute_student_researcher_match(db, stu, researcher, use_gemini=use_gemini))

    results.sort(key=lambda m: m.overall_score, reverse=True)
    return [serialize_match(m) for m in results]


@router.get("/matches/researcher", response_model=list[MatchOut])
def get_researcher_matches(
    project_id: int | None = Query(default=None),
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> list[MatchOut]:
    """Retrieve stored candidate matches for the current researcher."""
    query = db.query(Match).filter(Match.researcher_id == researcher.id)
    if project_id is not None:
        query = query.filter(Match.project_id == project_id)
    matches = query.order_by(Match.overall_score.desc()).all()
    return [serialize_match(m) for m in matches]

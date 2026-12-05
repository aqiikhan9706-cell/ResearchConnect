from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_current_researcher_profile,
    get_current_user,
)
from app.database import get_db
from app.models.profile import ResearcherProfile
from app.models.project import ResearchProject
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectOut, ProjectUpdate
from app.services.profile_service import parse_csv_items, sync_project_skills

router = APIRouter(prefix="/api/projects", tags=["Research Projects"])


def serialize_project(project: ResearchProject) -> ProjectOut:
    researcher = project.researcher
    data = ProjectOut.model_validate(project)
    data.researcher_name = researcher.full_name if researcher else ""
    data.researcher_designation = researcher.designation if researcher else ""
    data.skills = parse_csv_items(project.required_skills_text)
    data.application_count = len(project.applications) if project.applications is not None else 0
    return data


@router.get("", response_model=list[ProjectOut])
def browse_published_projects(
    q: str = Query(default="", max_length=150),
    research_field: str = Query(default="", max_length=120),
    academic_level: str = Query(default="", max_length=50),
    institution: str = Query(default="", max_length=150),
    db: Session = Depends(get_db),
) -> list[ProjectOut]:
    """Browse and search published research projects."""
    query = db.query(ResearchProject).filter(ResearchProject.status == "published")
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                ResearchProject.title.ilike(like),
                ResearchProject.description.ilike(like),
                ResearchProject.research_field.ilike(like),
                ResearchProject.required_skills_text.ilike(like),
            )
        )
    if research_field.strip():
        query = query.filter(ResearchProject.research_field.ilike(f"%{research_field.strip()}%"))
    if academic_level.strip() and academic_level.strip().lower() != "all":
        query = query.filter(ResearchProject.required_academic_level == academic_level.strip().lower())
    if institution.strip():
        query = query.filter(ResearchProject.institution.ilike(f"%{institution.strip()}%"))

    projects = query.order_by(ResearchProject.created_at.desc()).limit(100).all()
    return [serialize_project(p) for p in projects]


@router.get("/mine", response_model=list[ProjectOut])
def list_my_projects(
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> list[ProjectOut]:
    """List all research projects owned by the authenticated researcher."""
    projects = (
        db.query(ResearchProject)
        .filter(ResearchProject.researcher_id == researcher.id)
        .order_by(ResearchProject.updated_at.desc())
        .all()
    )
    return [serialize_project(p) for p in projects]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Create a new research project for the authenticated researcher."""
    project = ResearchProject(
        researcher_id=researcher.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        research_field=payload.research_field.strip(),
        required_skills_text=payload.required_skills.strip(),
        required_academic_level=payload.required_academic_level,
        min_cgpa=payload.min_cgpa,
        required_experience=payload.required_experience.strip(),
        students_required=payload.students_required,
        application_deadline=payload.application_deadline,
        institution=(payload.institution or researcher.institution).strip(),
        department=(payload.department or researcher.department).strip(),
        status=payload.status,
        weekly_hours_expected=payload.weekly_hours_expected,
    )
    db.add(project)
    db.flush()
    sync_project_skills(db, project)
    db.commit()
    db.refresh(project)
    return serialize_project(project)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Retrieve a research project by ID."""
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if project.status != "published":
        is_owner = (
            current_user.role == "researcher"
            and current_user.researcher_profile is not None
            and project.researcher_id == current_user.researcher_profile.id
        )
        if not is_owner and current_user.role != "admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Project is not published.")
    return serialize_project(project)


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Edit an existing project owned by the authenticated researcher."""
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if project.researcher_id != researcher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only edit your own projects.")

    data = payload.model_dump(exclude_unset=True)
    if "required_skills" in data:
        project.required_skills_text = (data.pop("required_skills") or "").strip()
    for field, value in data.items():
        setattr(project, field, value.strip() if isinstance(value, str) else value)

    sync_project_skills(db, project)
    db.commit()
    db.refresh(project)
    return serialize_project(project)


@router.post("/{project_id}/publish", response_model=ProjectOut)
def publish_project(
    project_id: int,
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Publish a draft/closed research project so students can discover and apply."""
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if project.researcher_id != researcher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only publish your own projects.")

    project.status = "published"
    db.commit()
    db.refresh(project)
    return serialize_project(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    researcher: ResearcherProfile = Depends(get_current_researcher_profile),
    db: Session = Depends(get_db),
) -> None:
    """Delete a project owned by the authenticated researcher."""
    project = db.get(ResearchProject, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    if project.researcher_id != researcher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own projects.")

    db.delete(project)
    db.commit()

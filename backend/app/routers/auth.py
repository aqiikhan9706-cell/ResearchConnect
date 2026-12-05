from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.database import get_db
from app.models.notification import EmailPreference
from app.models.profile import ResearcherProfile, StudentProfile
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    ResearcherRegisterRequest,
    StudentRegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.profile_service import (
    compute_researcher_completion,
    compute_student_completion,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register/student",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
def register_student(
    request: Request,
    payload: StudentRegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a new university student account and initialize their profile."""
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="student",
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = StudentProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        email=email,
        university=payload.university.strip(),
        department=payload.department.strip(),
        degree_program=payload.degree_program.strip(),
        academic_level=payload.academic_level,
    )
    profile.profile_completion = compute_student_completion(profile)
    db.add(profile)
    db.add(EmailPreference(user_id=user.id, email_opt_in=False))
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post(
    "/register/researcher",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
def register_researcher(
    request: Request,
    payload: ResearcherRegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a new researcher/professor account and initialize their profile."""
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="researcher",
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = ResearcherProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        institution=payload.institution.strip(),
        department=payload.department.strip(),
        designation=payload.designation.strip(),
    )
    profile.profile_completion = compute_researcher_completion(profile)
    db.add(profile)
    db.add(EmailPreference(user_id=user.id, email_opt_in=False))
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
@limiter.limit("20/minute")
def login(
    request: Request,
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an existing student, researcher, or admin user."""
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated by an administrator.",
        )

    token = create_access_token(subject=user.id, role=user.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user)) -> dict:
    """Stateless JWT logout acknowledgement."""
    return {"message": f"Logged out {current_user.email} successfully."}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user's account summary."""
    return UserOut.model_validate(current_user)

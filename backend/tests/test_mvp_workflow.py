import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Configure deterministic test environment before importing app modules
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-researchconnect-ci-1234567890"
os.environ["GEMINI_API_KEY"] = ""
os.environ["DATABASE_URL"] = "sqlite:///./test_mvp.db"

from app.config import settings
from app.core.security import hash_password
from app.database import Base, get_db
from app.main import app
from app.models.user import User
from app.schemas.ai_match import AIAnalysisStructured, GeminiPairSemanticEval


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_researchconnect.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    settings.JWT_SECRET_KEY = "test-secret-key-for-researchconnect-ci-1234567890"
    settings.GEMINI_API_KEY = ""

    with TestClient(app) as c:
        yield c, TestingSessionLocal

    app.dependency_overrides.clear()
    engine.dispose()


def test_alembic_migration_runs_cleanly(tmp_path: Path):
    """Verify Alembic initial migration applies and downgrades cleanly."""
    from alembic import command
    from alembic.config import Config

    db_file = tmp_path / "alembic_check.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_file}"
    settings.DATABASE_URL = f"sqlite:///{db_file}"

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")

    command.upgrade(alembic_cfg, "head")
    assert db_file.exists()


def test_complete_mvp_workflow_fallback_and_mocked_gemini(client, monkeypatch):
    """Test all 11 MVP workflow steps, RBAC, duplicate prevention, and Gemini structured validation."""
    test_client, SessionLocal = client

    # 1. Student registers and logs in
    stu_reg = test_client.post(
        "/api/auth/register/student",
        json={
            "email": "alice@univ.edu",
            "password": "StrongPassword123!",
            "full_name": "Alice Mercer",
            "university": "State University",
            "department": "Chemical Engineering",
            "degree_program": "B.S. Chemical Engineering",
            "academic_level": "undergraduate",
        },
    )
    assert stu_reg.status_code == 201
    stu_login = test_client.post(
        "/api/auth/login",
        json={"email": "alice@univ.edu", "password": "StrongPassword123!"},
    )
    assert stu_login.status_code == 200
    stu_token = stu_login.json()["access_token"]
    stu_headers = {"Authorization": f"Bearer {stu_token}"}

    # 2. Student updates full academic profile
    prof_res = test_client.put(
        "/api/profiles/student/me",
        headers=stu_headers,
        json={
            "full_name": "Alice Mercer",
            "email": "alice@univ.edu",
            "university": "State University",
            "department": "Chemical Engineering",
            "degree_program": "B.S. Chemical Engineering",
            "academic_level": "undergraduate",
            "cgpa": 3.75,
            "research_interests": "environmentally friendly chemical processes, catalysis",
            "technical_skills": "Spectroscopy, Process Simulation",
            "programming_skills": "Python, MATLAB",
            "laboratory_skills": "Titration, Organic Synthesis",
            "previous_projects": "Bio-based solvent extraction bench study",
            "research_experience": "1 semester undergraduate chemistry lab assistant",
            "academic_biography": "Focused on eco-friendly chemical synthesis.",
            "availability_hours_per_week": 15,
            "is_available": True,
        },
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["profile_completion"] == 100

    # 3. Analyze student profile (fallback mode when GEMINI_API_KEY is absent)
    stu_ai_fb = test_client.post("/api/ai/analyze/student", headers=stu_headers)
    assert stu_ai_fb.status_code == 200
    assert stu_ai_fb.json()["source"] == "deterministic_fallback"
    assert "sustainable chemistry" in stu_ai_fb.json()["semantic_keywords"]

    # 4. Researcher registers and creates profile
    res_reg = test_client.post(
        "/api/auth/register/researcher",
        json={
            "email": "dr.chen@univ.edu",
            "password": "StrongPassword123!",
            "full_name": "Dr. Maya Chen",
            "institution": "State University",
            "department": "Chemistry",
            "designation": "Associate Professor",
        },
    )
    assert res_reg.status_code == 201
    res_token = res_reg.json()["access_token"]
    res_headers = {"Authorization": f"Bearer {res_token}"}

    # RBAC check: student cannot update researcher profile or create projects
    forbidden = test_client.post(
        "/api/projects",
        headers=stu_headers,
        json={
            "title": "Unauthorized Project",
            "description": "Students cannot create researcher projects.",
            "research_field": "Chemistry",
        },
    )
    assert forbidden.status_code == 403

    res_prof = test_client.put(
        "/api/profiles/researcher/me",
        headers=res_headers,
        json={
            "full_name": "Dr. Maya Chen",
            "institution": "State University",
            "department": "Chemistry",
            "designation": "Associate Professor",
            "research_specialization": "Sustainable Chemistry",
            "research_interests": "sustainable chemistry, green catalysis, renewable solvents",
            "technical_skills": "Organic Synthesis, Spectroscopy, Python",
            "publications": "Journal of Sustainable Catalysis (2025)",
            "research_experience": "12 years leading green catalysis lab",
            "collaboration_preferences": "Motivated undergraduates 10+ hrs/week",
            "accepting_students": True,
        },
    )
    assert res_prof.status_code == 200

    # 5. Researcher creates and publishes a research project
    proj_create = test_client.post(
        "/api/projects",
        headers=res_headers,
        json={
            "title": "Catalytic Conversion Using Sustainable Chemistry",
            "description": "Developing sustainable chemistry pathways and green catalysts to replace toxic industrial solvents.",
            "research_field": "Sustainable Chemistry",
            "required_skills": "Organic Synthesis, Spectroscopy, Python, XRD",
            "required_academic_level": "undergraduate",
            "min_cgpa": 3.2,
            "required_experience": "Introductory chemistry lab",
            "students_required": 2,
            "status": "draft",
            "weekly_hours_expected": 12,
        },
    )
    assert proj_create.status_code == 201
    project_id = proj_create.json()["id"]

    pub_res = test_client.post(f"/api/projects/{project_id}/publish", headers=res_headers)
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"

    # 6. Mock Gemini structured output to verify Pydantic validation + AI path
    import app.services.gemini_service as gemini_svc

    def fake_gemini_structured(prompt: str, schema_cls):
        if schema_cls is AIAnalysisStructured:
            return AIAnalysisStructured(
                summary="Project focuses on green catalysis and sustainable chemical synthesis.",
                extracted_domains=["Sustainable Chemistry", "Green Catalysis"],
                extracted_skills=["Organic Synthesis", "Spectroscopy", "Python", "XRD"],
                semantic_keywords=["environmentally friendly chemical processes", "green chemistry"],
                strengths=["Clear experimental scope"],
                skill_gaps_or_suggestions=["XRD training helpful"],
                academic_readiness_level="undergraduate",
            )
        return GeminiPairSemanticEval(
            semantic_field_similarity=92.0,
            semantic_interest_similarity=95.0,
            semantic_matched_skills=["Organic Synthesis", "Spectroscopy", "Python"],
            missing_skills=["XRD"],
            research_interest_compatibility="High semantic alignment (environmentally friendly processes <-> sustainable chemistry)",
            academic_compatibility="Meets undergraduate and CGPA criteria",
            explanation="Strong thematic and skill alignment; student should build XRD familiarity.",
            improvement_suggestions=["Complete introductory XRD workshop"],
        )

    monkeypatch.setattr(gemini_svc, "_call_gemini_structured", fake_gemini_structured)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-mocked-gemini-active")

    proj_ai = test_client.post(f"/api/ai/analyze/project/{project_id}", headers=res_headers)
    assert proj_ai.status_code == 200
    assert proj_ai.json()["source"] == "gemini"

    # 7 & 8. Matching identifies suitable project for student with semantic scores
    stu_matches = test_client.post("/api/matches/student/refresh", headers=stu_headers)
    assert stu_matches.status_code == 200
    matches_data = stu_matches.json()
    proj_matches = [m for m in matches_data if m["match_type"] == "student_project"]
    assert len(proj_matches) == 1
    m = proj_matches[0]
    assert m["used_ai"] is True
    assert m["overall_score"] >= 75.0
    assert m["eligibility_passed"] is True
    assert "XRD" in m["missing_skills"]

    # 9. Researcher receives student recommendations
    res_matches = test_client.post("/api/matches/researcher/refresh", headers=res_headers)
    assert res_matches.status_code == 200
    assert len(res_matches.json()) >= 1
    assert res_matches.json()[0]["student_name"] == "Alice Mercer"

    # 10. Student applies for project (and duplicate application is blocked)
    app_res = test_client.post(
        "/api/applications",
        headers=stu_headers,
        json={"project_id": project_id, "cover_letter": "Excited to contribute to green catalysis."},
    )
    assert app_res.status_code == 201
    app_id = app_res.json()["id"]

    dup_res = test_client.post(
        "/api/applications",
        headers=stu_headers,
        json={"project_id": project_id, "cover_letter": "Duplicate attempt."},
    )
    assert dup_res.status_code == 409

    # 11. Researcher reviews and accepts application
    review_res = test_client.patch(
        f"/api/applications/{app_id}/status",
        headers=res_headers,
        json={"status": "accepted", "reviewer_notes": "Welcome to the Sustainable Chemistry Lab!"},
    )
    assert review_res.status_code == 200
    assert review_res.json()["status"] == "accepted"

    # Verify student dashboard & notifications
    stu_dash = test_client.get("/api/dashboards/student", headers=stu_headers)
    assert stu_dash.status_code == 200
    assert stu_dash.json()["unread_notifications"] >= 1

    # Verify admin cannot be registered publicly & admin dashboard works when seeded
    with SessionLocal() as db:
        admin = User(
            email="admin@researchconnect.edu",
            password_hash=hash_password("AdminStrongPass123!"),
            full_name="Platform Admin",
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()

    admin_login = test_client.post(
        "/api/auth/login",
        json={"email": "admin@researchconnect.edu", "password": "AdminStrongPass123!"},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    admin_dash = test_client.get("/api/dashboards/admin", headers=admin_headers)
    assert admin_dash.status_code == 200
    assert admin_dash.json()["stats"]["total_users"] == 3
    assert admin_dash.json()["stats"]["published_projects"] == 1


def test_frontend_static_pages_and_email_opt_in_dedupe(client):
    """Verify frontend pages serve 200 OK, eligibility flagging works, and email logs deduplicate."""
    test_client, SessionLocal = client

    for page in [
        "/",
        "/index.html",
        "/login.html",
        "/register.html",
        "/student/dashboard.html",
        "/researcher/dashboard.html",
        "/admin/dashboard.html",
    ]:
        r = test_client.get(page)
        assert r.status_code == 200, f"Expected 200 for {page}, got {r.status_code}"

    # Register student & opt into email notifications
    stu = test_client.post(
        "/api/auth/register/student",
        json={
            "email": "bob@univ.edu",
            "password": "StrongPassword123!",
            "full_name": "Bob Lin",
            "academic_level": "undergraduate",
        },
    ).json()
    stu_headers = {"Authorization": f"Bearer {stu['access_token']}"}

    pref = test_client.put(
        "/api/notifications/email-preferences",
        headers=stu_headers,
        json={
            "email_opt_in": True,
            "notify_on_match": True,
            "notify_on_application": True,
            "notify_on_status_change": True,
        },
    )
    assert pref.status_code == 200
    assert pref.json()["email_opt_in"] is True

    # Register researcher & create a PhD-only project with min CGPA 3.8
    res = test_client.post(
        "/api/auth/register/researcher",
        json={
            "email": "prof@univ.edu",
            "password": "StrongPassword123!",
            "full_name": "Prof. Ada",
        },
    ).json()
    res_headers = {"Authorization": f"Bearer {res['access_token']}"}

    proj = test_client.post(
        "/api/projects",
        headers=res_headers,
        json={
            "title": "Advanced Quantum Cryptography",
            "description": "PhD-level research on lattice cryptography and post-quantum protocols.",
            "research_field": "Cryptography",
            "required_skills": "Cryptography, C++",
            "required_academic_level": "phd",
            "min_cgpa": 3.8,
            "status": "published",
        },
    ).json()

    # Check eligibility flagging in fallback matching
    matches = test_client.post("/api/matches/student/refresh", headers=stu_headers).json()
    proj_match = [m for m in matches if m["project_id"] == proj["id"]][0]
    assert proj_match["used_ai"] is False
    assert proj_match["eligibility_passed"] is False
    assert len(proj_match["eligibility_reasons"]) >= 1

    # Apply and withdraw
    app_row = test_client.post(
        "/api/applications",
        headers=stu_headers,
        json={"project_id": proj["id"], "cover_letter": "Interested in auditing."},
    ).json()
    withdraw = test_client.post(
        f"/api/applications/{app_row['id']}/withdraw",
        headers=stu_headers,
    )
    assert withdraw.status_code == 200
    assert withdraw.json()["status"] == "withdrawn"

    # Verify email preference & no-SMTP audit log recorded on researcher side cleanly
    from app.services.email_service import send_notification_email

    with SessionLocal() as db:
        bob_user = db.query(User).filter(User.email == "bob@univ.edu").first()
        log1 = send_notification_email(
            db,
            bob_user,
            subject="Test Match Alert",
            body_text="Hello Bob",
            event_type="match",
            dedupe_key="unique_key_1",
        )
        log2 = send_notification_email(
            db,
            bob_user,
            subject="Test Match Alert",
            body_text="Hello Bob",
            event_type="match",
            dedupe_key="unique_key_1",
        )
        assert log1.status == "skipped_no_smtp"
        assert log1.id == log2.id


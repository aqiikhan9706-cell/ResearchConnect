# ResearchConnect AI

**ResearchConnect AI** is an AI-powered academic networking and research collaboration platform connecting **University Students**, **Researchers**, and **Professors**.

Built with **FastAPI**, **Neon PostgreSQL**, **SQLAlchemy + Alembic**, **Google Gemini AI**, and **Bootstrap 5**, the platform enables students to discover relevant research projects and faculty mentors, while helping researchers discover and evaluate best-fit student collaborators using transparent hybrid AI matching.

---

## Core Capabilities

### 1. Authentication & Role-Based Access Control
- Public registration for **Students** and **Researchers / Professors** (Admin accounts are **never** publicly registerable and are seeded only via CLI).
- **Argon2id** password hashing (`argon2-cffi`) and **JWT** bearer authentication (`PyJWT`).
- Role-protected endpoints and dashboards (`student`, `researcher`, `admin`).
- API rate limiting (`slowapi`) on registration, login, and AI endpoints.

### 2. Academic Profiles
- **Student Profile (14 fields + availability):** Full name, email, university, department, degree program, academic level, optional CGPA, research interests, technical skills, programming skills, laboratory skills, previous projects, research experience, academic biography, weekly availability hours, and availability toggle.
- **Researcher Profile (10 fields + availability):** Full name, institution, department, designation, research specialization, research interests, technical skills, publications, research experience, collaboration preferences, and accepting-students toggle.
- Automatic profile completion percentage calculation and normalized skill/interest tables.

### 3. Research Project Management
- Researchers can **create**, **edit**, **publish**, **close/complete**, and **delete** their own research projects.
- Project fields include title, description, research field, required skills, required academic level, optional minimum CGPA, required experience, number of students required, application deadline, institution, department, weekly hours expected, and status (`draft`, `published`, `closed`, `completed`).
- Public and student project discovery with live search and filtering.

### 4. Google Gemini AI Integration
- Uses the official **`google-genai`** Python SDK strictly on the backend (the `GEMINI_API_KEY` is never exposed to frontend code).
- Analyzes **student profiles**, **researcher profiles**, and **research projects** using structured JSON responses validated with **Pydantic** (`AIAnalysisStructured`, `GeminiPairSemanticEval`) and persisted in PostgreSQL (`ai_profile_analysis`).
- Understands semantic relationships across differing phrasing (e.g., matching *"environmentally friendly chemical processes"* with *"sustainable chemistry"*).
- Identifies missing skills and generates actionable improvement suggestions.
- Gracefully falls back to deterministic semantic expansion when Gemini is unavailable, explicitly labeling fallback outputs without fabricating AI claims.

### 5. Hybrid AI Matching Algorithm
Separates **semantic understanding** (Google Gemini AI) from **deterministic weighted scoring** (Python):

| Criterion | Weight |
|---|---:|
| Research field similarity | 30% |
| Skills compatibility | 25% |
| Research interests | 20% |
| Academic qualification | 15% |
| Availability | 10% |

- Produces an overall compatibility score from **0 to 100** (never claimed as a probability of success).
- Evaluates mandatory eligibility requirements (academic level, minimum CGPA, availability) separately and displays eligibility status and reasons alongside matching skills, missing skills, and an explanation.

### 6. Project Applications & Dashboards
- **Applications:** Students apply with a cover letter, view statuses (`pending`, `accepted`, `rejected`, `withdrawn`), and withdraw pending applications; duplicate applications are blocked at both API and database levels. Researchers review applicants, inspect match score snapshots, and accept or reject with reviewer notes.
- **Student Dashboard:** Profile completion, Gemini AI analysis card, recommended projects & researchers, match breakdowns, recent applications, and notifications.
- **Researcher Dashboard:** Profile info, project manager, recommended students, application review queue, and notifications.
- **Admin Dashboard:** Platform statistics, user activation/deactivation controls (protecting admin accounts), and project moderation.

### 7. In-App Notifications & Configurable SMTP Email
- Real-time in-app notifications for strong matches, new applications, and application status updates.
- Optional **SMTP email** delivery honoring per-user opt-in preferences (`email_preferences`) and deduplication audit logs (`email_logs`). Continues cleanly with in-app notifications if SMTP credentials are not configured.

---

## Technology Stack

- **Frontend:** HTML5, CSS3, JavaScript (ES Modules + Fetch API), Bootstrap 5, Bootstrap Icons
- **Backend:** Python, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings, SlowAPI
- **Database & ORM:** Neon PostgreSQL, SQLAlchemy 2.0, Alembic, `psycopg[binary]`
- **AI:** Official Google Gemini API (`google-genai`)
- **Security:** `PyJWT`, `argon2-cffi`, CORS middleware, frontend XSS output escaping
- **Email:** Python `smtplib` (configurable TLS/SMTP)

---

## Project Structure

```text
researchconnect/
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   │   └── 6ca39d602e61_initial_schema.py
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── app/
│   │   ├── core/
│   │   │   ├── dependencies.py   # JWT auth & role-based guards
│   │   │   ├── rate_limit.py     # SlowAPI limiter
│   │   │   ├── security.py       # Argon2id hashing & JWT helpers
│   │   │   └── seed_admin.py     # CLI-only admin bootstrap
│   │   ├── models/               # 15 SQLAlchemy models
│   │   ├── routers/              # auth, profiles, projects, ai_matching, applications, notifications, dashboards
│   │   ├── schemas/              # Pydantic request, response & Gemini structured schemas
│   │   ├── services/
│   │   │   ├── email_service.py
│   │   │   ├── gemini_service.py
│   │   │   ├── matching_service.py
│   │   │   └── profile_service.py
│   │   ├── config.py
│   │   ├── database.py
│   │   └── main.py
│   ├── tests/
│   │   └── test_mvp_workflow.py
│   ├── alembic.ini
│   ├── pytest.ini
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── admin/dashboard.html
│   ├── researcher/dashboard.html
│   ├── student/dashboard.html
│   ├── assets/
│   │   ├── css/styles.css
│   │   └── js/
│   │       ├── admin-dashboard.js
│   │       ├── api.js
│   │       ├── researcher-dashboard.js
│   │       └── student-dashboard.js
│   ├── index.html
│   ├── login.html
│   └── register.html
├── .gitignore
└── README.md
```

---

## Database Schema (15 Tables)

- `users`
- `student_profiles`
- `researcher_profiles`
- `research_projects`
- `skills`
- `student_skills`
- `researcher_skills`
- `student_interests`
- `project_skills`
- `project_applications`
- `ai_profile_analysis`
- `matches`
- `notifications`
- `email_preferences`
- `email_logs`

---

## Key API Endpoints

| Group | Endpoints |
|---|---|
| **System** | `GET /api/health` |
| **Auth** | `POST /api/auth/register/student`, `POST /api/auth/register/researcher`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` |
| **Profiles** | `GET/PUT /api/profiles/student/me`, `GET/PUT /api/profiles/researcher/me`, `GET /api/profiles/researchers`, `GET /api/profiles/researchers/{id}`, `GET /api/profiles/students/{id}` |
| **Projects** | `GET /api/projects`, `GET /api/projects/mine`, `POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}`, `POST /api/projects/{id}/publish` |
| **AI & Matching** | `POST /api/ai/analyze/student`, `POST /api/ai/analyze/researcher`, `POST /api/ai/analyze/project/{id}`, `GET /api/ai/analysis/{type}/{id}`, `POST/GET /api/matches/student[/refresh]`, `POST/GET /api/matches/researcher[/refresh]` |
| **Applications** | `POST /api/applications`, `GET /api/applications/student`, `POST /api/applications/{id}/withdraw`, `GET /api/applications/researcher`, `PATCH /api/applications/{id}/status` |
| **Notifications & Email** | `GET /api/notifications`, `POST /api/notifications/{id}/read`, `POST /api/notifications/read-all`, `GET/PUT /api/notifications/email-preferences`, `GET /api/notifications/email-logs` |
| **Dashboards** | `GET /api/dashboards/student`, `GET /api/dashboards/researcher`, `GET /api/dashboards/admin`, `PATCH /api/dashboards/admin/users/{id}/toggle-active`, `DELETE /api/dashboards/admin/projects/{id}` |

---

## Local Setup & Running

### 1. Create Virtual Environment & Install Dependencies

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `backend/.env.example` to `backend/.env` (**never commit `.env`**) and fill in:

- `DATABASE_URL` — Neon PostgreSQL connection string from https://console.neon.tech (`?sslmode=require`)
- `GEMINI_API_KEY` — Google Gemini API key from https://aistudio.google.com/apikey
- `GEMINI_MODEL` — e.g., `gemini-2.5-flash`
- `JWT_SECRET_KEY` — generate locally with:
  ```powershell
  .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
  ```
- *(Optional)* `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS`
- *(Optional)* `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_FULL_NAME`

### 3. Apply Database Migrations

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
```

### 4. (Optional) Seed an Admin Account

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.core.seed_admin
```

### 5. Run the Full-Stack Application

```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

- **Web UI:** http://127.0.0.1:8000
- **API Docs (Swagger):** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/api/health

### 6. Run Automated Tests

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
#   R e s e a r c h C o n n e c t  
 
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.core.rate_limit import limiter
from app.database import get_db
from app.routers import (
    ai_matching,
    applications,
    auth,
    dashboards,
    notifications,
    profiles,
    projects,
)

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="AI-Powered Academic Networking and Research Collaboration Platform",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

allowed_origins = list(
    {
        settings.FRONTEND_URL,
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    }
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["System"])
def health_check(db: Session = Depends(get_db)) -> dict:
    """Verify API readiness and Neon PostgreSQL database connectivity."""
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "database": "connected",
        "gemini_configured": settings.is_gemini_configured,
        "smtp_configured": settings.is_smtp_configured,
    }


app.include_router(auth.router)
app.include_router(profiles.router)
app.include_router(projects.router)
app.include_router(ai_matching.router)
app.include_router(applications.router)
app.include_router(notifications.router)
app.include_router(dashboards.router)

# Serve frontend static files on root after API routes
_FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if _FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")

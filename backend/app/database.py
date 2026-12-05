from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy models."""


def build_engine(database_url: str | None = None) -> Engine | None:
    """Create SQLAlchemy engine if a valid database URL is configured."""
    url = database_url or settings.sqlalchemy_database_url
    if not url:
        return None
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300 if not url.startswith("sqlite") else -1,
        connect_args=connect_args,
    )


engine = build_engine()
SessionLocal = (
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
    if engine is not None
    else None
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency providing a transactional database session."""
    if SessionLocal is None:
        raise RuntimeError(
            "DATABASE_URL is not configured. Add your Neon PostgreSQL connection string to backend/.env."
        )
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

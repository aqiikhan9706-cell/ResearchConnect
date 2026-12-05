from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ResearchConnect AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    FRONTEND_URL: str = "http://127.0.0.1:8000"

    # Database (Neon PostgreSQL)
    DATABASE_URL: str = ""

    # Official Google Gemini API
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # JWT Security
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Optional SMTP Configuration
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@researchconnect.local"
    SMTP_USE_TLS: bool = True

    # Optional Admin Bootstrap (never publicly registerable)
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""
    ADMIN_FULL_NAME: str = "System Administrator"

    @field_validator("ACCESS_TOKEN_EXPIRE_MINUTES", "SMTP_PORT", mode="before")
    @classmethod
    def parse_int_or_default(cls, v: object, info) -> int:
        if v in (None, ""):
            return 60 if info.field_name == "ACCESS_TOKEN_EXPIRE_MINUTES" else 587
        return int(v)

    @property
    def sqlalchemy_database_url(self) -> str:
        """Normalize Neon/Postgres connection URLs for SQLAlchemy + psycopg v3."""
        url = (self.DATABASE_URL or "").strip()
        if not url:
            return ""
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://") and "+psycopg" not in url:
            url = "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def is_gemini_configured(self) -> bool:
        key = (self.GEMINI_API_KEY or "").strip()
        return bool(key) and key != "your_gemini_api_key_here"

    @property
    def is_smtp_configured(self) -> bool:
        return bool(
            (self.SMTP_HOST or "").strip()
            and (self.SMTP_USERNAME or "").strip()
            and (self.SMTP_PASSWORD or "").strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

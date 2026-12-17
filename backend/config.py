"""Application configuration loaded from environment variables."""

from datetime import timedelta
import os
from pathlib import Path

from dotenv import load_dotenv

# Resolve project root directory: AI-Driven-Personal-Finance-Manager/
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH)


def _as_bool(value: str | None, default: bool = False) -> bool:
    """Parse boolean environment strings safely."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Base configuration shared across environments."""

    BASE_DIR = BASE_DIR

    # Flask & Session Security
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me-before-production")
    DEBUG = _as_bool(os.getenv("FLASK_DEBUG"), default=False)
    FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))

    SESSION_COOKIE_HTTPONLY = _as_bool(os.getenv("SESSION_COOKIE_HTTPONLY"), default=True)
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = _as_bool(os.getenv("SESSION_COOKIE_SECURE"), default=False)
    PERMANENT_SESSION_LIFETIME = timedelta(
        days=int(os.getenv("PERMANENT_SESSION_LIFETIME_DAYS", "7"))
    )

    # MySQL Database Settings
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "personal_finance_ai")
    DB_POOL_NAME = os.getenv("DB_POOL_NAME", "finance_pool")
    DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))

    # CORS Origins
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:8080,http://localhost:8080",
        ).split(",")
        if origin.strip()
    ]

    # Local ML Artifact & Dataset Paths
    ML_MODELS_DIR = BASE_DIR / os.getenv("ML_MODELS_DIR", "ml/saved_models")
    ML_DATASET_PATH = BASE_DIR / os.getenv("ML_DATASET_PATH", "ml/datasets/transactions.csv")
    SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG = True


class TestingConfig(Config):
    """Automated testing configuration."""

    TESTING = True
    DEBUG = False
    DB_NAME = os.getenv("TEST_DB_NAME", "personal_finance_ai_test")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}


def get_config(env_name: str | None = None) -> type[Config]:
    """Return the configuration class matching the active environment."""
    selected = (env_name or os.getenv("FLASK_ENV", "default")).lower()
    return CONFIG_MAP.get(selected, DevelopmentConfig)

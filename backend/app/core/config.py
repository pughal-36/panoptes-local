import os
import secrets
from pathlib import Path
from typing import List

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent

# Load local environment files without overriding explicit process environment variables
load_dotenv(REPO_ROOT / ".env.local", override=False)
load_dotenv(BACKEND_DIR / ".env", override=False)


def normalize_database_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and not url.startswith("postgresql+"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _default_postgres_url() -> str:
    host = os.getenv("POSTGRES_HOST", "127.0.0.1").strip()
    port = os.getenv("POSTGRES_PORT", "5433").strip()
    db = os.getenv("POSTGRES_DB", "panoptes_local").strip()
    user = os.getenv("POSTGRES_USER", "panoptes").strip()
    password = os.getenv("POSTGRES_PASSWORD", "panoptes_local_dev").strip()
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{db}"


def _resolve_backend_relative(raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate.resolve()
    return (BACKEND_DIR / candidate).resolve()


def _resolve_model_dir(data_dir: Path) -> Path:
    explicit = os.getenv("PANOPTES_MODEL_DIR", "").strip()
    if explicit:
        return _resolve_backend_relative(explicit)
    return (data_dir / "models").resolve()


def _parse_cors_origins() -> List[str]:
    raw = os.getenv(
        "PANOPTES_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )
    origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
    return origins or ["http://localhost:3000", "http://127.0.0.1:3000"]


def _resolve_auth_secret() -> str:
    secret = os.getenv("PANOPTES_AUTH_SECRET", "").strip()
    if secret:
        return secret
    env_mode = os.getenv("PANOPTES_ENV", "local").lower()
    if env_mode in {"production", "prod"}:
        raise RuntimeError(
            "PANOPTES_AUTH_SECRET must be set in production environments."
        )
    return secrets.token_hex(32)


class Settings:
    def __init__(self) -> None:
        self.backend_dir: Path = BACKEND_DIR
        raw_data_dir = os.getenv("PANOPTES_DATA_DIR", "").strip()
        self.data_dir: Path = (
            _resolve_backend_relative(raw_data_dir)
            if raw_data_dir
            else (BACKEND_DIR / "data").resolve()
        )
        self.upload_dir: Path = (self.data_dir / "uploads").resolve()
        self.report_dir: Path = (self.data_dir / "reports").resolve()
        self.temp_dir: Path = (self.data_dir / "tmp").resolve()
        self.model_dir: Path = _resolve_model_dir(self.data_dir)
        self.preset_dir: Path = (BACKEND_DIR / "presets").resolve()

        self.database_url: str = normalize_database_url(
            os.getenv("DATABASE_URL", _default_postgres_url())
        )
        self.cors_origins: List[str] = _parse_cors_origins()
        self.auth_secret: str = _resolve_auth_secret()
        self.token_ttl_seconds: int = int(
            os.getenv("PANOPTES_TOKEN_TTL_SECONDS", "86400")
        )
        self.max_upload_bytes: int = int(
            os.getenv("PANOPTES_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024))
        )
        self.ocr_timeout_seconds: int = int(
            os.getenv("PANOPTES_OCR_TIMEOUT_SECONDS", "60")
        )


settings = Settings()

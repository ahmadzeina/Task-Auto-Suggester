"""Central configuration for the Task Auto-Suggester backend.

Every tunable is resolved from the environment exactly once through
:func:`load_settings`, so the rest of the application never reads
``os.environ`` directly.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

# Shared limits. The request schemas, the engine and the docs all use these.
MIN_TASK_LENGTH = 3
MAX_TASK_LENGTH = 200
MAX_COMMENT_LENGTH = 500
MIN_TOP_K = 1
MAX_TOP_K = 25
MIN_THRESHOLD = 0.0
MAX_THRESHOLD = 1.0


def _env_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name, "").strip()
    return Path(raw).expanduser().resolve() if raw else default


def _env_int(name: str, default: int, *, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _env_float(name: str, default: float, *, minimum: float, maximum: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.environ.get(name, "")
    if not raw.strip():
        return default
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime settings for the API, engine and persistence layer."""

    dataset_path: Path
    database_path: Path
    legacy_data_dir: Path
    frontend_dist: Path
    embedding_model: str
    spacy_model: str
    default_top_k: int
    default_threshold: float
    feedback_step: float
    max_adjustment: float
    cors_origins: tuple[str, ...]
    log_level: str
    history_page_size: int
    environment: str
    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


def load_settings() -> Settings:
    """Build settings from ``TAS_*`` environment variables."""

    default_top_k = _env_int("TAS_DEFAULT_TOP_K", 5, minimum=MIN_TOP_K, maximum=MAX_TOP_K)
    default_threshold = _env_float(
        "TAS_DEFAULT_THRESHOLD", 0.45, minimum=MIN_THRESHOLD, maximum=MAX_THRESHOLD
    )
    return Settings(
        dataset_path=_env_path("TAS_DATASET_PATH", BACKEND_DIR / "data" / "tasks.csv"),
        database_path=_env_path("TAS_DATABASE_PATH", BACKEND_DIR / "data" / "app.db"),
        legacy_data_dir=_env_path("TAS_LEGACY_DATA_DIR", BACKEND_DIR / "data" / "legacy"),
        frontend_dist=_env_path("TAS_FRONTEND_DIST", PROJECT_ROOT / "frontend" / "dist"),
        embedding_model=os.environ.get("TAS_EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
        spacy_model=os.environ.get("TAS_SPACY_MODEL", "en_core_web_sm"),
        default_top_k=default_top_k,
        default_threshold=default_threshold,
        feedback_step=_env_float("TAS_FEEDBACK_STEP", 0.05, minimum=0.0, maximum=0.5),
        max_adjustment=_env_float("TAS_MAX_ADJUSTMENT", 0.5, minimum=0.0, maximum=1.0),
        cors_origins=_env_list(
            "TAS_CORS_ORIGINS",
            ("http://localhost:5173", "http://127.0.0.1:5173"),
        ),
        log_level=os.environ.get("TAS_LOG_LEVEL", "INFO").upper(),
        history_page_size=_env_int("TAS_HISTORY_PAGE_SIZE", 20, minimum=1, maximum=100),
        environment=os.environ.get("TAS_ENV", "development").lower(),
        jwt_secret_key=os.environ.get("TAS_JWT_SECRET_KEY", "dev-secret-change-in-production"),
        jwt_algorithm=os.environ.get("TAS_JWT_ALGORITHM", "HS256"),
        access_token_expire_minutes=_env_int("TAS_ACCESS_TOKEN_EXPIRE_MINUTES", 30, minimum=5, maximum=10080),
    )

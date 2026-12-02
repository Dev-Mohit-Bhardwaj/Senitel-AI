"""Core configuration for SENTINEL AI backend and ML services."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv

# Resolve project root: backend/app/core/config.py -> SENTINEL-AI root
PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    """Application settings loaded from environment variables with safe defaults."""

    APP_NAME: str = os.getenv("APP_NAME", "SENTINEL AI")
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = os.getenv("APP_ENV", "development")
    DEBUG: bool = os.getenv("DEBUG", "true").lower() in {"1", "true", "yes"}

    BACKEND_HOST: str = os.getenv("BACKEND_HOST", "127.0.0.1")
    BACKEND_PORT: int = int(os.getenv("BACKEND_PORT") or os.getenv("PORT", "8000"))

    @property
    def CORS_ORIGINS(self) -> List[str]:
        raw = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
        )
        origins = [o.strip() for o in raw.split(",") if o.strip()]
        render_url = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
        if render_url and render_url not in origins:
            origins.append(render_url)
        return origins

    # Paths
    PROJECT_ROOT: Path = PROJECT_ROOT
    DATA_DIR: Path = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data"))).resolve()
    RAW_DATASETS_SOURCE_DIR: Path = Path(
        os.getenv("RAW_DATASETS_SOURCE_DIR", str(PROJECT_ROOT / "Datasets"))
    ).resolve()
    MODEL_ARTIFACTS_DIR: Path = Path(
        os.getenv("MODEL_ARTIFACTS_DIR", str(PROJECT_ROOT / "ml_engine" / "models"))
    ).resolve()
    REPORTS_DIR: Path = Path(
        os.getenv("REPORTS_DIR", str(PROJECT_ROOT / "ml_engine" / "reports"))
    ).resolve()
    THREAT_INTEL_CACHE_DIR: Path = Path(
        os.getenv("THREAT_INTEL_CACHE_DIR", str(PROJECT_ROOT / "data" / "external"))
    ).resolve()
    FRONTEND_DIST_DIR: Path = Path(
        os.getenv("FRONTEND_DIST_DIR", str(PROJECT_ROOT / "frontend" / "dist"))
    ).resolve()

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(PROJECT_ROOT / 'sentinel_ai.db').as_posix()}"
    )

    # Threat Intelligence
    NVD_API_KEY: str = os.getenv("NVD_API_KEY", "")
    THREAT_INTEL_TIMEOUT_SECONDS: float = float(
        os.getenv("THREAT_INTEL_TIMEOUT_SECONDS", "12")
    )

    # Engine Parameters
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "500"))
    ALERT_COOLDOWN_SECONDS: int = int(os.getenv("ALERT_COOLDOWN_SECONDS", "30"))
    PROGRESSION_WINDOW_SECONDS: int = int(os.getenv("PROGRESSION_WINDOW_SECONDS", "300"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    for directory in (
        settings.DATA_DIR,
        settings.DATA_DIR / "raw" / "cicids2017",
        settings.DATA_DIR / "raw" / "cicids2018",
        settings.DATA_DIR / "raw" / "unsw_nb15",
        settings.DATA_DIR / "processed",
        settings.DATA_DIR / "external",
        settings.DATA_DIR / "sample",
        settings.MODEL_ARTIFACTS_DIR,
        settings.REPORTS_DIR,
        settings.THREAT_INTEL_CACHE_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
    return settings

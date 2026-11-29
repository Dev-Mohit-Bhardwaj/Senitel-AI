"""SENTINEL AI FastAPI Application Entry Point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.app.api import (
    alerts,
    analytics,
    datasets,
    intelligence,
    models,
    monitoring,
    prediction,
    progression,
)
from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.database.session import engine, init_db
from backend.app.services.classifier import ClassifierService
from backend.app.services.traffic_replay import TrafficReplayManager

logger = get_logger("main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    logger.info("Initializing database tables...")
    init_db()
    ClassifierService.get_instance()
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    yield
    await TrafficReplayManager.get_instance().stop()
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description="Intelligent Network Threat Detection & Attack Progression Intelligence Platform",
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", tags=["System"])
    async def health_check() -> dict:
        db_ok = False
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False
        classifier = ClassifierService.get_instance()
        replay = TrafficReplayManager.get_instance()
        return {
            "status": "healthy" if db_ok else "degraded",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.APP_ENV,
            "database_connected": db_ok,
            "model_loaded": classifier.is_ready,
            "model_version": classifier.get_metadata().get("model_version"),
            "simulation_state": replay.state,
        }

    app.include_router(analytics.router)
    app.include_router(datasets.router)
    app.include_router(prediction.router)
    app.include_router(monitoring.router)
    app.include_router(alerts.router)
    app.include_router(progression.router)
    app.include_router(intelligence.router)
    app.include_router(models.router)

    return app


app = create_app()

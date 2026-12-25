"""FastAPI monolith entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.core.logging import configure_logging
from app.services.job_sync_service import seed_default_sources


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables and seed default job platforms/portals on startup."""
    init_db()
    with SessionLocal() as db:
        seed_default_sources(db)
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI monolith application."""
    settings = get_settings()
    configure_logging(settings.debug)

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Monolith backend for fetching global jobs, matching candidate resumes with AI, and automating applications.",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_router)

    @application.get("/", tags=["Root"])
    def root():
        return {
            "app": settings.app_name,
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return application


app = create_app()

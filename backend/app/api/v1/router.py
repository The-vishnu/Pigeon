"""API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1 import health, integrations, jobs, providers, sources

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(sources.router)
api_router.include_router(jobs.router)
api_router.include_router(providers.router)
api_router.include_router(integrations.router)

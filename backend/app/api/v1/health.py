"""Health and readiness endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.connectors.registry import list_connectors
from app.core.config import get_settings
from app.core.database import get_db
from app.schemas.common import HealthResponse
from app.services.ai_router import get_configured_ai_providers
from app.services.otp_service import check_redis_status

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify API, database, Redis OTP store, AI provider readiness, and job connectors."""
    settings = get_settings()
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"error: {exc}"

    redis_status = await check_redis_status(settings)

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        app_name=settings.app_name,
        environment=settings.app_env,
        database=db_status,
        redis=redis_status,
        configured_ai_providers=get_configured_ai_providers(settings),
        available_connectors=[c.connector_type for c in list_connectors()],
    )

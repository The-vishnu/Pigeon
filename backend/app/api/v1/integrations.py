"""Workspace integrations (Gmail, GitHub, Slack) catalog & Redis OTP auth endpoints."""

from typing import Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.provider import (
    OtpRequestPayload,
    OtpRequestResponse,
    OtpVerifyPayload,
    OtpVerifyResponse,
    ThirdPartyProviderOut,
)
from app.services.connection_service import (
    disconnect_catalog_connection,
    list_catalog_connections,
    request_connection_otp,
    verify_connection_otp,
)

router = APIRouter(prefix="/integrations", tags=["Workspace Integrations"])

WORKSPACE_INTEGRATIONS: List[Dict[str, object]] = [
    {
        "provider_key": "gmail",
        "display_name": "Gmail",
        "category": "Email & Outreach",
        "description": "Send tailored applications, track recruiter replies, and detect interview invites.",
        "domain": "gmail.com",
        "feed_active": True,
    },
    {
        "provider_key": "github",
        "display_name": "GitHub",
        "category": "Developer Profile",
        "description": "Sync repositories, languages, and commit activity into your AI match profile.",
        "domain": "github.com",
        "feed_active": True,
    },
    {
        "provider_key": "slack",
        "display_name": "Slack",
        "category": "Real-Time Alerts",
        "description": "Receive instant Slack DM notifications for 90%+ job matches and auto-apply runs.",
        "domain": "slack.com",
        "feed_active": True,
    },
]

_INTEGRATION_MAP = {str(item["provider_key"]): item for item in WORKSPACE_INTEGRATIONS}
_NOT_FOUND = "Unknown workspace integration."


@router.get("", response_model=List[ThirdPartyProviderOut])
def list_workspace_integrations(db: Session = Depends(get_db)) -> List[ThirdPartyProviderOut]:
    """List Gmail, GitHub, and Slack integration statuses."""
    return list_catalog_connections(db, WORKSPACE_INTEGRATIONS)


@router.post("/{integration_key}/otp/request", response_model=OtpRequestResponse)
async def request_integration_otp(integration_key: str, payload: OtpRequestPayload) -> OtpRequestResponse:
    """Issue a 6-digit Redis OTP to verify Gmail, GitHub, or Slack."""
    return await request_connection_otp(_INTEGRATION_MAP, integration_key, payload.identifier, _NOT_FOUND)


@router.post("/{integration_key}/otp/verify", response_model=OtpVerifyResponse)
async def verify_integration_otp(
    integration_key: str,
    payload: OtpVerifyPayload,
    db: Session = Depends(get_db),
) -> OtpVerifyResponse:
    """Verify the Redis OTP code and connect Gmail, GitHub, or Slack."""
    return await verify_connection_otp(
        db, _INTEGRATION_MAP, integration_key, payload.identifier, payload.otp_code, _NOT_FOUND
    )


@router.delete("/{integration_key}/disconnect", response_model=ThirdPartyProviderOut)
def disconnect_integration(integration_key: str, db: Session = Depends(get_db)) -> ThirdPartyProviderOut:
    """Disconnect Gmail, GitHub, or Slack."""
    return disconnect_catalog_connection(db, _INTEGRATION_MAP, integration_key, _NOT_FOUND)

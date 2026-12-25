"""Third-party job provider catalog & Redis OTP authentication endpoints."""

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

router = APIRouter(prefix="/providers", tags=["Third-Party Providers"])

THIRD_PARTY_PROVIDERS: List[Dict[str, object]] = [
    {
        "provider_key": "remoteok",
        "display_name": "RemoteOK",
        "category": "Global Remote",
        "description": "Worldwide remote engineering, AI, product, and design listings.",
        "domain": "remoteok.com",
        "feed_active": True,
    },
    {
        "provider_key": "wellfound",
        "display_name": "Wellfound",
        "category": "Startups & Equity",
        "description": "Connect your Wellfound account via OTP to sync & apply to global startups.",
        "domain": "wellfound.com",
        "feed_active": False,
    },
    {
        "provider_key": "remotive",
        "display_name": "Remotive",
        "category": "Global Remote",
        "description": "Curated remote tech positions from distributed international teams.",
        "domain": "remotive.com",
        "feed_active": True,
    },
    {
        "provider_key": "arbeitnow",
        "display_name": "Arbeitnow",
        "category": "Europe & Visa",
        "description": "European and international roles featuring visa-sponsored opportunities.",
        "domain": "arbeitnow.com",
        "feed_active": True,
    },
    {
        "provider_key": "linkedin",
        "display_name": "LinkedIn Jobs",
        "category": "Global Network",
        "description": "Authenticate via verification code to link your LinkedIn job alerts.",
        "domain": "linkedin.com",
        "feed_active": False,
    },
    {
        "provider_key": "indeed",
        "display_name": "Indeed",
        "category": "Global Aggregator",
        "description": "Connect your Indeed email via OTP to manage global applications.",
        "domain": "indeed.com",
        "feed_active": False,
    },
    {
        "provider_key": "glassdoor",
        "display_name": "Glassdoor",
        "category": "Salaries & Roles",
        "description": "Verify with OTP to pair company salary insights and job feeds.",
        "domain": "glassdoor.com",
        "feed_active": False,
    },
    {
        "provider_key": "naukri",
        "display_name": "Naukri",
        "category": "India & APAC",
        "description": "Authenticate via verification code to sync India & APAC tech openings.",
        "domain": "naukri.com",
        "feed_active": False,
    },
]

_PROVIDER_MAP = {str(p["provider_key"]): p for p in THIRD_PARTY_PROVIDERS}
_NOT_FOUND = "Unknown third-party job provider."


@router.get("", response_model=List[ThirdPartyProviderOut])
def list_third_party_providers(db: Session = Depends(get_db)) -> List[ThirdPartyProviderOut]:
    """List all third-party job providers and the user's OTP connection state."""
    return list_catalog_connections(db, THIRD_PARTY_PROVIDERS)


@router.post("/{provider_key}/otp/request", response_model=OtpRequestResponse)
async def request_provider_otp(provider_key: str, payload: OtpRequestPayload) -> OtpRequestResponse:
    """Issue a 6-digit OTP stored in Redis for a third-party job provider."""
    return await request_connection_otp(_PROVIDER_MAP, provider_key, payload.identifier, _NOT_FOUND)


@router.post("/{provider_key}/otp/verify", response_model=OtpVerifyResponse)
async def verify_provider_otp(
    provider_key: str,
    payload: OtpVerifyPayload,
    db: Session = Depends(get_db),
) -> OtpVerifyResponse:
    """Verify the Redis OTP code and mark the third-party provider as connected."""
    return await verify_connection_otp(
        db, _PROVIDER_MAP, provider_key, payload.identifier, payload.otp_code, _NOT_FOUND
    )


@router.delete("/{provider_key}/disconnect", response_model=ThirdPartyProviderOut)
def disconnect_provider(provider_key: str, db: Session = Depends(get_db)) -> ThirdPartyProviderOut:
    """Disconnect a third-party job provider account."""
    return disconnect_catalog_connection(db, _PROVIDER_MAP, provider_key, _NOT_FOUND)

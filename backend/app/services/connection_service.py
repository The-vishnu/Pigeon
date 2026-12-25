"""Shared service for catalog listing and Redis OTP connection lifecycle."""

from datetime import datetime, timezone
from typing import Dict, List

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.provider_connection import ProviderConnection
from app.schemas.provider import (
    OtpRequestResponse,
    OtpVerifyResponse,
    ThirdPartyProviderOut,
)
from app.services.otp_service import issue_otp, verify_otp


def build_connection_out(
    meta: Dict[str, object],
    conn: ProviderConnection | None,
) -> ThirdPartyProviderOut:
    """Map catalog metadata and optional DB connection row to response schema."""
    return ThirdPartyProviderOut(
        provider_key=str(meta["provider_key"]),
        display_name=str(meta["display_name"]),
        category=str(meta["category"]),
        description=str(meta["description"]),
        domain=str(meta["domain"]),
        feed_active=bool(meta.get("feed_active", False)),
        connection_status=conn.status if conn else "disconnected",
        account_identifier=conn.account_identifier if conn else "",
        verified_at=conn.verified_at if conn else None,
    )


def list_catalog_connections(
    db: Session,
    catalog: List[Dict[str, object]],
) -> List[ThirdPartyProviderOut]:
    """Return catalog items merged with persisted connection state."""
    keys = [str(item["provider_key"]) for item in catalog]
    rows = db.scalars(
        select(ProviderConnection).where(ProviderConnection.provider_key.in_(keys))
    ).all()
    by_key = {row.provider_key: row for row in rows}
    return [build_connection_out(meta, by_key.get(str(meta["provider_key"]))) for meta in catalog]


async def request_connection_otp(
    catalog_map: Dict[str, Dict[str, object]],
    item_key: str,
    identifier: str,
    not_found_detail: str,
) -> OtpRequestResponse:
    """Issue a 6-digit Redis OTP for a catalog provider or integration."""
    key = item_key.strip().lower()
    meta = catalog_map.get(key)
    if not meta:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=not_found_detail)

    settings = get_settings()
    code, ttl, backend = await issue_otp(key, identifier, settings)
    return OtpRequestResponse(
        provider_key=key,
        identifier=identifier.strip(),
        expires_in_seconds=ttl,
        storage_backend=backend,
        message=f"6-digit verification code sent for {meta['display_name']} (expires in {ttl // 60}m).",
        dev_otp_code=code if settings.otp_dev_return_code else None,
    )


async def verify_connection_otp(
    db: Session,
    catalog_map: Dict[str, Dict[str, object]],
    item_key: str,
    identifier: str,
    otp_code: str,
    not_found_detail: str,
) -> OtpVerifyResponse:
    """Verify Redis OTP and persist connected status in SQLite."""
    key = item_key.strip().lower()
    meta = catalog_map.get(key)
    if not meta:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=not_found_detail)

    settings = get_settings()
    ok, message, backend = await verify_otp(key, identifier, otp_code, settings)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)

    conn = db.scalar(select(ProviderConnection).where(ProviderConnection.provider_key == key))
    now = datetime.now(timezone.utc)
    if conn is None:
        conn = ProviderConnection(
            provider_key=key,
            display_name=str(meta["display_name"]),
            account_identifier=identifier.strip(),
            status="connected",
            verified_at=now,
        )
        db.add(conn)
    else:
        conn.account_identifier = identifier.strip()
        conn.status = "connected"
        conn.verified_at = now

    db.commit()
    db.refresh(conn)

    return OtpVerifyResponse(
        provider=build_connection_out(meta, conn),
        storage_backend=backend,
        message=f"{meta['display_name']} authenticated and connected.",
    )


def disconnect_catalog_connection(
    db: Session,
    catalog_map: Dict[str, Dict[str, object]],
    item_key: str,
    not_found_detail: str,
) -> ThirdPartyProviderOut:
    """Disconnect a persisted provider or integration account."""
    key = item_key.strip().lower()
    meta = catalog_map.get(key)
    if not meta:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=not_found_detail)

    conn = db.scalar(select(ProviderConnection).where(ProviderConnection.provider_key == key))
    if conn is not None:
        conn.status = "disconnected"
        conn.account_identifier = ""
        conn.verified_at = None
        db.commit()
        db.refresh(conn)

    return build_connection_out(meta, conn)

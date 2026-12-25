"""Schemas for third-party job providers and Redis OTP authentication."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ThirdPartyProviderOut(BaseModel):
    provider_key: str
    display_name: str
    category: str
    description: str
    domain: str
    feed_active: bool
    connection_status: str  # "connected" | "disconnected"
    account_identifier: str = ""
    verified_at: Optional[datetime] = None


class OtpRequestPayload(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=180, examples=["candidate@example.com"])


class OtpRequestResponse(BaseModel):
    provider_key: str
    identifier: str
    expires_in_seconds: int
    storage_backend: str  # "redis" | "memory-fallback"
    message: str
    dev_otp_code: Optional[str] = None


class OtpVerifyPayload(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=180, examples=["candidate@example.com"])
    otp_code: str = Field(..., min_length=4, max_length=10, examples=["482910"])


class OtpVerifyResponse(BaseModel):
    provider: ThirdPartyProviderOut
    storage_backend: str
    message: str

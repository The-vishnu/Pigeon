"""Redis-backed OTP generation and verification service with graceful local fallback."""

import json
import logging
import secrets
import time
from typing import Dict, Optional, Tuple

import redis.asyncio as redis_async

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

MAX_OTP_ATTEMPTS = 5
_MEMORY_STORE: Dict[str, Tuple[str, float]] = {}


def _otp_key(provider_key: str, identifier: str) -> str:
    clean_id = identifier.strip().lower()
    return f"pigeon:otp:{provider_key.strip().lower()}:{clean_id}"


def _prune_memory_store() -> None:
    now = time.time()
    expired = [k for k, (_, exp) in _MEMORY_STORE.items() if exp <= now]
    for k in expired:
        _MEMORY_STORE.pop(k, None)


async def check_redis_status(settings: Optional[Settings] = None) -> str:
    """Return 'ok' if Redis responds to PING, otherwise 'memory-fallback'."""
    cfg = settings or get_settings()
    client = redis_async.from_url(cfg.redis_url, decode_responses=True, socket_connect_timeout=1.0)
    try:
        await client.ping()
        return "ok"
    except Exception:
        return "memory-fallback"
    finally:
        await client.aclose()


async def issue_otp(
    provider_key: str,
    identifier: str,
    settings: Optional[Settings] = None,
) -> Tuple[str, int, str]:
    """Generate a 6-digit OTP and persist it in Redis (or local memory fallback) with TTL."""
    cfg = settings or get_settings()
    code = f"{secrets.randbelow(900000) + 100000}"
    key = _otp_key(provider_key, identifier)
    payload = json.dumps({"code": code, "attempts": 0})
    ttl = cfg.otp_ttl_seconds

    client = redis_async.from_url(cfg.redis_url, decode_responses=True, socket_connect_timeout=1.5)
    try:
        await client.set(key, payload, ex=ttl)
        return code, ttl, "redis"
    except Exception as exc:
        logger.warning("Redis unavailable (%s); storing OTP in local memory fallback.", exc)
        _prune_memory_store()
        _MEMORY_STORE[key] = (payload, time.time() + ttl)
        return code, ttl, "memory-fallback"
    finally:
        await client.aclose()


async def verify_otp(
    provider_key: str,
    identifier: str,
    otp_code: str,
    settings: Optional[Settings] = None,
) -> Tuple[bool, str, str]:
    """Verify an OTP stored in Redis (or local memory fallback). Returns (ok, message, backend)."""
    cfg = settings or get_settings()
    key = _otp_key(provider_key, identifier)
    submitted = otp_code.strip()

    client = redis_async.from_url(cfg.redis_url, decode_responses=True, socket_connect_timeout=1.5)
    try:
        raw = await client.get(key)
        backend = "redis"
    except Exception as exc:
        logger.warning("Redis unavailable (%s); checking local memory fallback.", exc)
        _prune_memory_store()
        mem_entry = _MEMORY_STORE.get(key)
        raw = mem_entry[0] if mem_entry else None
        backend = "memory-fallback"
    finally:
        await client.aclose()

    if not raw:
        return False, "Verification code expired or not requested.", backend

    data = json.loads(raw)
    attempts = int(data.get("attempts", 0))
    if attempts >= MAX_OTP_ATTEMPTS:
        return False, "Too many invalid attempts. Request a new code.", backend

    if secrets.compare_digest(str(data.get("code", "")), submitted):
        if backend == "redis":
            del_client = redis_async.from_url(cfg.redis_url, decode_responses=True, socket_connect_timeout=1.5)
            try:
                await del_client.delete(key)
            finally:
                await del_client.aclose()
        else:
            _MEMORY_STORE.pop(key, None)
        return True, "Verified and connected.", backend

    # Increment attempt counter while preserving remaining TTL
    data["attempts"] = attempts + 1
    updated_payload = json.dumps(data)
    if backend == "redis":
        upd_client = redis_async.from_url(cfg.redis_url, decode_responses=True, socket_connect_timeout=1.5)
        try:
            ttl_left = await upd_client.ttl(key)
            await upd_client.set(key, updated_payload, ex=max(ttl_left, 30))
        finally:
            await upd_client.aclose()
    else:
        _, exp = _MEMORY_STORE.get(key, ("", time.time() + 60))
        _MEMORY_STORE[key] = (updated_payload, exp)

    remaining = MAX_OTP_ATTEMPTS - data["attempts"]
    return False, f"Invalid code. {remaining} attempt(s) remaining.", backend

"""Service to seed job sources, fetch jobs concurrently, and upsert them into SQLite/SQL."""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import NormalizedJob
from app.connectors.registry import get_connector
from app.core.config import get_settings
from app.models.job import Job, JobSource
from app.schemas.job import SourceSyncResult, SyncResponse

logger = logging.getLogger(__name__)

DEFAULT_SOURCES = [
    {
        "name": "Remotive (Global Remote)",
        "connector_type": "remotive",
        "source_kind": "platform",
        "portal_slug": "",
        "enabled": True,
    },
    {
        "name": "Arbeitnow (EU / International / Visa)",
        "connector_type": "arbeitnow",
        "source_kind": "platform",
        "portal_slug": "",
        "enabled": True,
    },
    {
        "name": "RemoteOK (Worldwide Remote)",
        "connector_type": "remoteok",
        "source_kind": "platform",
        "portal_slug": "",
        "enabled": True,
    },
    {
        "name": "Stripe Careers (Greenhouse)",
        "connector_type": "greenhouse",
        "source_kind": "company_portal",
        "portal_slug": "stripe",
        "enabled": True,
    },
    {
        "name": "Linear Careers (Ashby)",
        "connector_type": "ashby",
        "source_kind": "company_portal",
        "portal_slug": "linear",
        "enabled": True,
    },
]


def seed_default_sources(db: Session) -> None:
    """Insert default job platforms and sample company portals if the table is empty."""
    existing = db.scalar(select(JobSource.id).limit(1))
    if existing is not None:
        return

    for item in DEFAULT_SOURCES:
        db.add(JobSource(**item))
    db.commit()


async def _fetch_for_source(
    client: httpx.AsyncClient,
    source: JobSource,
    query: Optional[str],
    limit: int,
) -> Tuple[JobSource, List[NormalizedJob], Optional[str]]:
    """Fetch jobs for a single source, capturing errors cleanly."""
    try:
        connector = get_connector(source.connector_type)
        jobs = await connector.fetch_jobs(
            client,
            portal_slug=source.portal_slug,
            query=query,
            limit=limit,
        )
        return source, jobs, None
    except Exception as exc:
        logger.warning("Failed to fetch jobs for source '%s' (%s): %s", source.name, source.connector_type, exc)
        return source, [], str(exc)


def _upsert_jobs_for_source(
    db: Session,
    source: JobSource,
    normalized_jobs: List[NormalizedJob],
) -> Tuple[int, int]:
    """Insert new jobs or update existing ones for the given source."""
    if not normalized_jobs:
        return 0, 0

    external_ids = [j.external_id for j in normalized_jobs]
    existing_rows = db.scalars(
        select(Job).where(
            Job.connector_type == source.connector_type,
            Job.external_id.in_(external_ids),
        )
    ).all()
    existing_by_ext: Dict[str, Job] = {row.external_id: row for row in existing_rows}

    now = datetime.now(timezone.utc)
    inserted = 0
    updated = 0

    for item in normalized_jobs:
        tags_json = json.dumps(item.tags, ensure_ascii=False)
        raw_json = json.dumps(item.raw_metadata, ensure_ascii=False, default=str)

        existing = existing_by_ext.get(item.external_id)
        if existing is None:
            job = Job(
                source_id=source.id,
                connector_type=source.connector_type,
                external_id=item.external_id,
                title=item.title[:255],
                company=item.company[:180],
                location=item.location[:180],
                country=item.country[:100] if item.country else None,
                is_remote=item.is_remote,
                visa_sponsored=item.visa_sponsored,
                employment_type=item.employment_type[:80] if item.employment_type else None,
                salary_text=item.salary_text[:180] if item.salary_text else None,
                tags_json=tags_json,
                description=item.description,
                apply_url=item.apply_url[:1000],
                posted_at=item.posted_at,
                fetched_at=now,
                raw_metadata_json=raw_json,
            )
            db.add(job)
            existing_by_ext[item.external_id] = job
            inserted += 1
        else:
            existing.source_id = source.id
            existing.title = item.title[:255]
            existing.company = item.company[:180]
            existing.location = item.location[:180]
            existing.country = item.country[:100] if item.country else None
            existing.is_remote = item.is_remote
            existing.visa_sponsored = item.visa_sponsored
            existing.employment_type = item.employment_type[:80] if item.employment_type else None
            existing.salary_text = item.salary_text[:180] if item.salary_text else None
            existing.tags_json = tags_json
            existing.description = item.description
            existing.apply_url = item.apply_url[:1000]
            existing.posted_at = item.posted_at
            existing.fetched_at = now
            existing.raw_metadata_json = raw_json
            updated += 1

    return inserted, updated


async def sync_sources(
    db: Session,
    *,
    source_ids: Optional[List[int]] = None,
    query: Optional[str] = None,
    limit_per_source: int = 25,
    http_client: Optional[httpx.AsyncClient] = None,
) -> SyncResponse:
    """Fetch jobs from configured sources concurrently and persist them."""
    stmt = select(JobSource)
    if source_ids:
        stmt = stmt.where(JobSource.id.in_(source_ids))
    else:
        stmt = stmt.where(JobSource.enabled.is_(True))

    sources = db.scalars(stmt.order_by(JobSource.id.asc())).all()
    if not sources:
        return SyncResponse(
            total_sources_processed=0,
            total_fetched=0,
            total_inserted=0,
            total_updated=0,
            results=[],
        )

    settings = get_settings()
    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(
        timeout=settings.fetch_timeout_seconds,
        follow_redirects=True,
    )

    try:
        fetch_results = await asyncio.gather(
            *(_fetch_for_source(client, src, query, limit_per_source) for src in sources)
        )
    finally:
        if owns_client:
            await client.aclose()

    now = datetime.now(timezone.utc)
    results: List[SourceSyncResult] = []
    total_fetched = 0
    total_inserted = 0
    total_updated = 0

    for source, jobs, error_msg in fetch_results:
        source.last_synced_at = now
        if error_msg is not None:
            source.last_sync_status = "error"
            source.last_sync_message = error_msg
            source.last_job_count = 0
            results.append(
                SourceSyncResult(
                    source_id=source.id,
                    source_name=source.name,
                    connector_type=source.connector_type,
                    portal_slug=source.portal_slug,
                    status="error",
                    fetched_count=0,
                    inserted_count=0,
                    updated_count=0,
                    message=error_msg,
                )
            )
            continue

        inserted, updated = _upsert_jobs_for_source(db, source, jobs)
        fetched_count = len(jobs)
        source.last_sync_status = "success"
        source.last_sync_message = f"Fetched {fetched_count} jobs ({inserted} new, {updated} updated)."
        source.last_job_count = fetched_count

        total_fetched += fetched_count
        total_inserted += inserted
        total_updated += updated

        results.append(
            SourceSyncResult(
                source_id=source.id,
                source_name=source.name,
                connector_type=source.connector_type,
                portal_slug=source.portal_slug,
                status="success",
                fetched_count=fetched_count,
                inserted_count=inserted,
                updated_count=updated,
                message=source.last_sync_message,
            )
        )

    db.commit()

    return SyncResponse(
        total_sources_processed=len(sources),
        total_fetched=total_fetched,
        total_inserted=total_inserted,
        total_updated=total_updated,
        results=results,
    )

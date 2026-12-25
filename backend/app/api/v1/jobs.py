"""Job fetching, syncing, and querying endpoints."""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.job import Job
from app.schemas.job import JobListResponse, JobOut, SyncRequest, SyncResponse
from app.services.job_sync_service import sync_sources

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def _to_job_out(job: Job) -> JobOut:
    try:
        tags = json.loads(job.tags_json or "[]")
    except json.JSONDecodeError:
        tags = []
    return JobOut(
        id=job.id,
        source_id=job.source_id,
        source_name=job.source.name if job.source else job.connector_type,
        connector_type=job.connector_type,
        external_id=job.external_id,
        title=job.title,
        company=job.company,
        location=job.location,
        country=job.country,
        is_remote=job.is_remote,
        visa_sponsored=job.visa_sponsored,
        employment_type=job.employment_type,
        salary_text=job.salary_text,
        tags=tags if isinstance(tags, list) else [],
        description=job.description,
        apply_url=job.apply_url,
        posted_at=job.posted_at,
        fetched_at=job.fetched_at,
    )


@router.post("/sync", response_model=SyncResponse)
async def trigger_job_sync(
    payload: Optional[SyncRequest] = None,
    db: Session = Depends(get_db),
) -> SyncResponse:
    """Fetch jobs from enabled platforms and company portals and store them in the database."""
    req = payload or SyncRequest()
    return await sync_sources(
        db,
        source_ids=req.source_ids,
        query=req.query,
        limit_per_source=req.limit_per_source,
    )


@router.get("", response_model=JobListResponse)
def list_jobs(
    q: Optional[str] = Query(default=None, description="Keyword search across title, company, tags, description"),
    country: Optional[str] = Query(default=None, description="Filter by country or location substring"),
    company: Optional[str] = Query(default=None, description="Filter by company name"),
    connector_type: Optional[str] = Query(default=None, description="Filter by platform/portal connector"),
    source_id: Optional[int] = Query(default=None, description="Filter by configured source ID"),
    is_remote: Optional[bool] = Query(default=None, description="Filter remote vs onsite/hybrid"),
    visa_sponsored: Optional[bool] = Query(default=None, description="Filter visa-sponsored postings"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> JobListResponse:
    """Search and filter fetched jobs stored in the monolith database."""
    filters = []
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                Job.title.ilike(pattern),
                Job.company.ilike(pattern),
                Job.tags_json.ilike(pattern),
                Job.description.ilike(pattern),
            )
        )
    if country and country.strip():
        c_pattern = f"%{country.strip()}%"
        filters.append(or_(Job.country.ilike(c_pattern), Job.location.ilike(c_pattern)))
    if company and company.strip():
        filters.append(Job.company.ilike(f"%{company.strip()}%"))
    if connector_type and connector_type.strip():
        filters.append(Job.connector_type == connector_type.strip().lower())
    if source_id is not None:
        filters.append(Job.source_id == source_id)
    if is_remote is not None:
        filters.append(Job.is_remote.is_(is_remote))
    if visa_sponsored is not None:
        filters.append(Job.visa_sponsored.is_(visa_sponsored))

    total = db.scalar(select(func.count(Job.id)).where(*filters)) or 0

    # Round-robin rank within each source so page 1 mixes all platforms and company portals
    ranked_subq = (
        select(
            Job.id.label("job_id"),
            func.row_number()
            .over(
                partition_by=Job.source_id,
                order_by=(Job.posted_at.desc().nullslast(), Job.id.desc()),
            )
            .label("source_rank"),
        )
        .where(*filters)
        .subquery()
    )

    rows = db.scalars(
        select(Job)
        .join(ranked_subq, Job.id == ranked_subq.c.job_id)
        .options(joinedload(Job.source))
        .order_by(
            ranked_subq.c.source_rank.asc(),
            Job.posted_at.desc().nullslast(),
            Job.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()

    return JobListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[_to_job_out(row) for row in rows],
    )


@router.get("/{job_id}", response_model=JobOut)
def get_job_detail(job_id: int, db: Session = Depends(get_db)) -> JobOut:
    """Return full details for a single fetched job."""
    job = db.scalar(select(Job).options(joinedload(Job.source)).where(Job.id == job_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return _to_job_out(job)

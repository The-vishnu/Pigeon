"""Job sources (platforms & company career portals) management endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.registry import get_connector, list_connectors
from app.core.database import get_db
from app.models.job import JobSource
from app.schemas.job import ConnectorInfo, JobSourceCreate, JobSourceOut, JobSourceUpdate

router = APIRouter(prefix="/sources", tags=["Job Sources"])


@router.get("/connectors", response_model=List[ConnectorInfo])
def get_available_connectors() -> List[ConnectorInfo]:
    """List all supported job platforms and company ATS portal connectors."""
    return [
        ConnectorInfo(
            connector_type=c.connector_type,
            display_name=c.display_name,
            source_kind=c.source_kind,
            requires_slug=c.requires_slug,
            description=c.description,
        )
        for c in list_connectors()
    ]


@router.get("", response_model=List[JobSourceOut])
def list_job_sources(db: Session = Depends(get_db)) -> List[JobSource]:
    """List all configured job platforms and company portals."""
    return list(db.scalars(select(JobSource).order_by(JobSource.id.asc())).all())


@router.post("", response_model=JobSourceOut, status_code=status.HTTP_201_CREATED)
def create_job_source(payload: JobSourceCreate, db: Session = Depends(get_db)) -> JobSource:
    """Register a new job platform or direct company career portal (Greenhouse, Lever, Ashby)."""
    try:
        connector = get_connector(payload.connector_type)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    slug = payload.portal_slug.strip().lower()
    if connector.requires_slug and not slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Connector '{connector.connector_type}' requires a non-empty portal_slug.",
        )

    existing = db.scalar(
        select(JobSource).where(
            JobSource.connector_type == connector.connector_type,
            JobSource.portal_slug == slug,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Source '{connector.connector_type}' with slug '{slug}' already exists (id={existing.id}).",
        )

    source = JobSource(
        name=payload.name.strip(),
        connector_type=connector.connector_type,
        source_kind=connector.source_kind,
        portal_slug=slug,
        enabled=payload.enabled,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.patch("/{source_id}", response_model=JobSourceOut)
def update_job_source(source_id: int, payload: JobSourceUpdate, db: Session = Depends(get_db)) -> JobSource:
    """Enable/disable or rename a configured job source."""
    source = db.get(JobSource, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job source not found.")

    if payload.name is not None:
        source.name = payload.name.strip()
    if payload.enabled is not None:
        source.enabled = payload.enabled

    db.commit()
    db.refresh(source)
    return source


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job_source(source_id: int, db: Session = Depends(get_db)) -> None:
    """Remove a configured job source and its fetched jobs."""
    source = db.get(JobSource, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job source not found.")
    db.delete(source)
    db.commit()

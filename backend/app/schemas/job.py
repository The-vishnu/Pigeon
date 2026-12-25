"""Job and JobSource Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class JobSourceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120, examples=["Stripe Careers"])
    connector_type: str = Field(..., min_length=2, max_length=50, examples=["greenhouse"])
    portal_slug: str = Field(default="", max_length=120, examples=["stripe"])
    enabled: bool = True


class JobSourceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    enabled: Optional[bool] = None


class JobSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    connector_type: str
    source_kind: str
    portal_slug: str
    enabled: bool
    last_synced_at: Optional[datetime] = None
    last_sync_status: Optional[str] = None
    last_sync_message: Optional[str] = None
    last_job_count: int
    created_at: datetime


class ConnectorInfo(BaseModel):
    connector_type: str
    display_name: str
    source_kind: str
    requires_slug: bool
    description: str


class JobOut(BaseModel):
    id: int
    source_id: int
    source_name: str
    connector_type: str
    external_id: str
    title: str
    company: str
    location: str
    country: Optional[str] = None
    is_remote: bool
    visa_sponsored: bool
    employment_type: Optional[str] = None
    salary_text: Optional[str] = None
    tags: List[str] = []
    description: str
    apply_url: str
    posted_at: Optional[datetime] = None
    fetched_at: datetime


class JobListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[JobOut]


class SyncRequest(BaseModel):
    source_ids: Optional[List[int]] = Field(
        default=None,
        description="Optional list of source IDs to sync. Syncs all enabled sources if omitted.",
    )
    query: Optional[str] = Field(
        default=None,
        description="Optional keyword filter passed to connectors or applied post-fetch.",
    )
    limit_per_source: int = Field(default=60, ge=1, le=250)


class SourceSyncResult(BaseModel):
    source_id: int
    source_name: str
    connector_type: str
    portal_slug: str
    status: str
    fetched_count: int
    inserted_count: int
    updated_count: int
    message: str


class SyncResponse(BaseModel):
    total_sources_processed: int
    total_fetched: int
    total_inserted: int
    total_updated: int
    results: List[SourceSyncResult]

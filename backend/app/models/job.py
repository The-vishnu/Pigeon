"""Job and JobSource ORM models."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class JobSource(Base):
    """Configured job board platform or direct company ATS portal."""

    __tablename__ = "job_sources"
    __table_args__ = (
        UniqueConstraint("connector_type", "portal_slug", name="uq_source_connector_slug"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    connector_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    source_kind: Mapped[str] = mapped_column(String(30), nullable=False, default="platform")
    portal_slug: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    last_sync_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_job_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    jobs: Mapped[list["Job"]] = relationship("Job", back_populates="source", cascade="all, delete-orphan")


class Job(Base):
    """Normalized job posting fetched from a platform or company portal."""

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("connector_type", "external_id", name="uq_job_connector_external"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("job_sources.id", ondelete="CASCADE"), nullable=False)
    connector_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(180), nullable=False, default="Remote")
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    is_remote: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    visa_sponsored: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    employment_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    salary_text: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    apply_url: Mapped[str] = mapped_column(String(1000), nullable=False)

    posted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    raw_metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")

    source: Mapped[JobSource] = relationship("JobSource", back_populates="jobs")

"""Base connector contract and normalization utilities."""

import html
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional

import httpx
from bs4 import BeautifulSoup


def _fix_mojibake(text: str) -> str:
    """Repair common UTF-8 bytes mistakenly decoded as cp1252/latin-1."""
    if any(marker in text for marker in ("â€", "Ã", "Â")):
        for enc in ("cp1252", "latin-1"):
            try:
                return text.encode(enc).decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    return text


def strip_html(raw_html: Optional[str]) -> str:
    """Convert HTML (including HTML-escaped markup) to clean readable plain text with preserved bullets."""
    if not raw_html:
        return ""
    unescaped = html.unescape(html.unescape(raw_html))
    soup = BeautifulSoup(unescaped, "html.parser")
    for li in soup.find_all("li"):
        li_text = li.get_text(" ", strip=True)
        if li_text and not li_text.startswith(("•", "-", "*")):
            li.string = f"• {li_text}"
    text = soup.get_text(separator="\n")
    text = _fix_mojibake(text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def parse_datetime(value: Any) -> Optional[datetime]:
    """Best-effort parser for ISO-8601 strings, RFC-2822 strings, or Unix timestamps."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        # Lever uses millisecond epochs while RemoteOK uses second epochs.
        ts = value / 1000.0 if value > 1e12 else float(value)
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(cleaned)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
        try:
            dt = parsedate_to_datetime(value)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            return None
    return None


def infer_is_remote(location: str, title: str = "", tags: Optional[List[str]] = None) -> bool:
    """Detect whether a posting supports remote work."""
    haystack = " ".join([location, title, " ".join(tags or [])]).lower()
    return any(keyword in haystack for keyword in ("remote", "anywhere", "work from home", "wfh", "distributed"))


def matches_query(job: "NormalizedJob", query: Optional[str]) -> bool:
    """Filter normalized jobs locally when an upstream API lacks search params."""
    if not query or not query.strip():
        return True
    q = query.strip().lower()
    haystack = " ".join(
        [job.title, job.company, job.location, job.country or "", " ".join(job.tags), job.description]
    ).lower()
    return q in haystack


@dataclass
class NormalizedJob:
    """Unified job structure produced by every platform and company portal connector."""

    external_id: str
    title: str
    company: str
    apply_url: str
    location: str = "Remote"
    country: Optional[str] = None
    is_remote: bool = False
    visa_sponsored: bool = False
    employment_type: Optional[str] = None
    salary_text: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    description: str = ""
    posted_at: Optional[datetime] = None
    raw_metadata: Dict[str, Any] = field(default_factory=dict)


class BaseJobConnector(ABC):
    """Abstract base class for job platform and company ATS portal connectors."""

    connector_type: str = ""
    display_name: str = ""
    source_kind: str = "platform"  # "platform" or "company_portal"
    requires_slug: bool = False
    description: str = ""

    @abstractmethod
    async def fetch_jobs(
        self,
        client: httpx.AsyncClient,
        *,
        portal_slug: str = "",
        query: Optional[str] = None,
        limit: int = 50,
    ) -> List[NormalizedJob]:
        """Fetch and normalize jobs from the target platform or company portal."""

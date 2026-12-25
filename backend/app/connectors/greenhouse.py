"""Greenhouse company career portal connector."""

import html
from typing import List, Optional

import httpx

from app.connectors.base import (
    BaseJobConnector,
    NormalizedJob,
    infer_is_remote,
    matches_query,
    parse_datetime,
    strip_html,
)


class GreenhouseConnector(BaseJobConnector):
    connector_type = "greenhouse"
    display_name = "Greenhouse Company Portal"
    source_kind = "company_portal"
    requires_slug = True
    description = "Direct jobs from any company hosted on Greenhouse (use board token slug, e.g. 'stripe')."

    BASE_URL = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"

    async def fetch_jobs(
        self,
        client: httpx.AsyncClient,
        *,
        portal_slug: str = "",
        query: Optional[str] = None,
        limit: int = 50,
    ) -> List[NormalizedJob]:
        slug = portal_slug.strip()
        if not slug:
            raise ValueError("Greenhouse connector requires a non-empty portal_slug.")

        url = self.BASE_URL.format(slug=slug)
        response = await client.get(url, params={"content": "true"})
        response.raise_for_status()
        payload = response.json()

        company_name = slug.replace("-", " ").title()
        jobs: List[NormalizedJob] = []
        for item in payload.get("jobs", []):
            location_obj = item.get("location") or {}
            location = str(location_obj.get("name") or "Unspecified")
            departments = [str(d.get("name")) for d in (item.get("departments") or []) if d.get("name")]
            title = str(item.get("title") or "Untitled Role")
            raw_content = html.unescape(item.get("content") or "")

            normalized = NormalizedJob(
                external_id=f"{slug}:{item['id']}",
                title=title,
                company=str(item.get("company_name") or company_name),
                apply_url=str(item.get("absolute_url") or ""),
                location=location,
                country=location.split(",")[-1].strip() if "," in location else None,
                is_remote=infer_is_remote(location, title),
                visa_sponsored=False,
                employment_type=None,
                salary_text=None,
                tags=departments,
                description=strip_html(raw_content),
                posted_at=parse_datetime(item.get("updated_at")),
                raw_metadata={"portal_slug": slug, "departments": departments},
            )
            if matches_query(normalized, query):
                jobs.append(normalized)
            if len(jobs) >= limit:
                break
        return jobs

"""Lever company career portal connector."""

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


class LeverConnector(BaseJobConnector):
    connector_type = "lever"
    display_name = "Lever Company Portal"
    source_kind = "company_portal"
    requires_slug = True
    description = "Direct jobs from any company hosted on Lever (use company slug, e.g. 'spotify')."

    BASE_URL = "https://api.lever.co/v0/postings/{slug}"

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
            raise ValueError("Lever connector requires a non-empty portal_slug.")

        url = self.BASE_URL.format(slug=slug)
        response = await client.get(url, params={"mode": "json"})
        response.raise_for_status()
        payload = response.json()

        company_name = slug.replace("-", " ").title()
        jobs: List[NormalizedJob] = []
        if not isinstance(payload, list):
            return jobs

        for item in payload:
            categories = item.get("categories") or {}
            location = str(categories.get("location") or "Unspecified")
            title = str(item.get("text") or "Untitled Role")
            tags = [str(v) for k, v in categories.items() if k in ("team", "department") and v]
            description = item.get("descriptionPlain") or strip_html(item.get("description"))

            normalized = NormalizedJob(
                external_id=f"{slug}:{item['id']}",
                title=title,
                company=company_name,
                apply_url=str(item.get("applyUrl") or item.get("hostedUrl") or ""),
                location=location,
                country=location.split(",")[-1].strip() if "," in location else None,
                is_remote=infer_is_remote(location, title) or str(item.get("workplaceType", "")).lower() == "remote",
                visa_sponsored=False,
                employment_type=categories.get("commitment"),
                salary_text=None,
                tags=tags,
                description=description,
                posted_at=parse_datetime(item.get("createdAt")),
                raw_metadata={"portal_slug": slug, "workplace_type": item.get("workplaceType")},
            )
            if matches_query(normalized, query):
                jobs.append(normalized)
            if len(jobs) >= limit:
                break
        return jobs

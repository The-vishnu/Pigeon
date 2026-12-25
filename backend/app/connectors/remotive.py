"""Remotive job board connector (global remote jobs)."""

from typing import List, Optional

import httpx

from app.connectors.base import BaseJobConnector, NormalizedJob, parse_datetime, strip_html


class RemotiveConnector(BaseJobConnector):
    connector_type = "remotive"
    display_name = "Remotive"
    source_kind = "platform"
    requires_slug = False
    description = "Global remote tech, product, and engineering jobs from Remotive."

    BASE_URL = "https://remotive.com/api/remote-jobs"

    async def fetch_jobs(
        self,
        client: httpx.AsyncClient,
        *,
        portal_slug: str = "",
        query: Optional[str] = None,
        limit: int = 50,
    ) -> List[NormalizedJob]:
        params = {"limit": limit}
        if query and query.strip():
            params["search"] = query.strip()

        response = await client.get(self.BASE_URL, params=params)
        response.raise_for_status()
        payload = response.json()

        jobs: List[NormalizedJob] = []
        for item in payload.get("jobs", [])[:limit]:
            location = item.get("candidate_required_location") or "Worldwide"
            tags = [str(t) for t in (item.get("tags") or []) if t]
            if item.get("category"):
                tags.append(str(item["category"]))

            jobs.append(
                NormalizedJob(
                    external_id=str(item["id"]),
                    title=str(item.get("title") or "Untitled Role"),
                    company=str(item.get("company_name") or "Unknown Company"),
                    apply_url=str(item.get("url") or ""),
                    location=location,
                    country="Global" if "worldwide" in location.lower() else location,
                    is_remote=True,
                    visa_sponsored=False,
                    employment_type=item.get("job_type"),
                    salary_text=item.get("salary") or None,
                    tags=tags,
                    description=strip_html(item.get("description")),
                    posted_at=parse_datetime(item.get("publication_date")),
                    raw_metadata={"category": item.get("category")},
                )
            )
        return jobs

"""Arbeitnow job board connector (European, international, and visa-sponsored jobs)."""

from typing import List, Optional

import httpx

from app.connectors.base import BaseJobConnector, NormalizedJob, matches_query, parse_datetime, strip_html


class ArbeitnowConnector(BaseJobConnector):
    connector_type = "arbeitnow"
    display_name = "Arbeitnow"
    source_kind = "platform"
    requires_slug = False
    description = "International and European tech roles, including visa-sponsored positions."

    BASE_URL = "https://www.arbeitnow.com/api/job-board-api"

    async def fetch_jobs(
        self,
        client: httpx.AsyncClient,
        *,
        portal_slug: str = "",
        query: Optional[str] = None,
        limit: int = 50,
    ) -> List[NormalizedJob]:
        response = await client.get(self.BASE_URL)
        response.raise_for_status()
        payload = response.json()

        jobs: List[NormalizedJob] = []
        for item in payload.get("data", []):
            tags = [str(t) for t in (item.get("tags") or []) if t]
            job_types = [str(jt) for jt in (item.get("job_types") or []) if jt]
            description = strip_html(item.get("description"))
            location = str(item.get("location") or "Remote")
            visa_flag = any("visa" in t.lower() for t in tags) or "visa sponsorship" in description.lower()

            normalized = NormalizedJob(
                external_id=str(item.get("slug") or item.get("url")),
                title=str(item.get("title") or "Untitled Role"),
                company=str(item.get("company_name") or "Unknown Company"),
                apply_url=str(item.get("url") or ""),
                location=location,
                country=location.split(",")[-1].strip() if "," in location else location,
                is_remote=bool(item.get("remote", False)),
                visa_sponsored=visa_flag,
                employment_type=", ".join(job_types) if job_types else None,
                salary_text=None,
                tags=tags,
                description=description,
                posted_at=parse_datetime(item.get("created_at")),
                raw_metadata={"job_types": job_types},
            )
            if matches_query(normalized, query):
                jobs.append(normalized)
            if len(jobs) >= limit:
                break
        return jobs

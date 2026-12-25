"""RemoteOK public job feed connector."""

from typing import List, Optional

import httpx

from app.connectors.base import BaseJobConnector, NormalizedJob, matches_query, parse_datetime, strip_html


class RemoteOKConnector(BaseJobConnector):
    connector_type = "remoteok"
    display_name = "RemoteOK"
    source_kind = "platform"
    requires_slug = False
    description = "Worldwide remote software, AI, design, and operations jobs from RemoteOK."

    BASE_URL = "https://remoteok.com/api"

    async def fetch_jobs(
        self,
        client: httpx.AsyncClient,
        *,
        portal_slug: str = "",
        query: Optional[str] = None,
        limit: int = 50,
    ) -> List[NormalizedJob]:
        headers = {"User-Agent": "AI-Job-Automation-Platform/1.0"}
        response = await client.get(self.BASE_URL, headers=headers)
        response.raise_for_status()
        payload = response.json()

        jobs: List[NormalizedJob] = []
        if not isinstance(payload, list):
            return jobs

        for item in payload:
            if not isinstance(item, dict) or not item.get("id") or not item.get("position"):
                continue

            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")
            salary_text = None
            if salary_min and salary_max:
                salary_text = f"${salary_min:,} - ${salary_max:,}"
            elif salary_min:
                salary_text = f"From ${salary_min:,}"

            location = str(item.get("location") or "Worldwide")
            tags = [str(t) for t in (item.get("tags") or []) if t]

            normalized = NormalizedJob(
                external_id=str(item["id"]),
                title=str(item.get("position") or "Untitled Role"),
                company=str(item.get("company") or "Unknown Company"),
                apply_url=str(item.get("apply_url") or item.get("url") or ""),
                location=location,
                country="Global" if "worldwide" in location.lower() else location,
                is_remote=True,
                visa_sponsored=False,
                employment_type="Full-time",
                salary_text=salary_text,
                tags=tags,
                description=strip_html(item.get("description")),
                posted_at=parse_datetime(item.get("date") or item.get("epoch")),
                raw_metadata={"slug": item.get("slug")},
            )
            if matches_query(normalized, query):
                jobs.append(normalized)
            if len(jobs) >= limit:
                break
        return jobs

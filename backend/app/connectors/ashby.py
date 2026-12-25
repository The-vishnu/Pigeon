"""Ashby company career portal connector."""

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


class AshbyConnector(BaseJobConnector):
    connector_type = "ashby"
    display_name = "Ashby Company Portal"
    source_kind = "company_portal"
    requires_slug = True
    description = "Direct jobs from any company hosted on Ashby (use job board slug, e.g. 'linear')."

    BASE_URL = "https://api.ashbyhq.com/posting-api/job-board/{slug}"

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
            raise ValueError("Ashby connector requires a non-empty portal_slug.")

        url = self.BASE_URL.format(slug=slug)
        response = await client.get(url)
        response.raise_for_status()
        payload = response.json()

        company_name = slug.replace("-", " ").title()
        jobs: List[NormalizedJob] = []
        for item in payload.get("jobs", []):
            location = str(item.get("location") or "Unspecified")
            title = str(item.get("title") or "Untitled Role")
            tags = [str(item[k]) for k in ("department", "team") if item.get(k)]
            description = item.get("descriptionPlain") or strip_html(item.get("descriptionHtml"))

            normalized = NormalizedJob(
                external_id=f"{slug}:{item['id']}",
                title=title,
                company=company_name,
                apply_url=str(item.get("applyUrl") or item.get("jobUrl") or ""),
                location=location,
                country=location.split(",")[-1].strip() if "," in location else None,
                is_remote=bool(item.get("isRemote")) or infer_is_remote(location, title),
                visa_sponsored=False,
                employment_type=item.get("employmentType"),
                salary_text=None,
                tags=tags,
                description=description,
                posted_at=parse_datetime(item.get("publishedAt")),
                raw_metadata={"portal_slug": slug},
            )
            if matches_query(normalized, query):
                jobs.append(normalized)
            if len(jobs) >= limit:
                break
        return jobs

"""Unit tests for all job platform and company portal connectors."""

import json

import httpx
import pytest

from app.connectors.arbeitnow import ArbeitnowConnector
from app.connectors.ashby import AshbyConnector
from app.connectors.greenhouse import GreenhouseConnector
from app.connectors.lever import LeverConnector
from app.connectors.remoteok import RemoteOKConnector
from app.connectors.remotive import RemotiveConnector


def _mock_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_remotive_connector():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "search=python" in str(request.url)
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 101,
                        "url": "https://remotive.com/jobs/101",
                        "title": "Senior Python Engineer",
                        "company_name": "Acme AI",
                        "category": "Software Development",
                        "tags": ["python", "fastapi"],
                        "job_type": "full_time",
                        "publication_date": "2026-12-01T10:00:00Z",
                        "candidate_required_location": "Worldwide",
                        "salary": "$120k - $150k",
                        "description": "<p>Build <strong>AI</strong> services.</p>",
                    }
                ]
            },
        )

    async with _mock_client(handler) as client:
        jobs = await RemotiveConnector().fetch_jobs(client, query="python", limit=10)

    assert len(jobs) == 1
    assert jobs[0].external_id == "101"
    assert jobs[0].company == "Acme AI"
    assert jobs[0].is_remote is True
    assert jobs[0].country == "Global"
    assert "Build\nAI\nservices." in jobs[0].description


async def test_arbeitnow_connector_detects_visa_and_filters():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "slug": "backend-berlin-1",
                        "company_name": "EuroTech",
                        "title": "Backend Engineer",
                        "description": "<p>Visa sponsorship provided for relocation.</p>",
                        "remote": False,
                        "url": "https://www.arbeitnow.com/view/backend-berlin-1",
                        "tags": ["Python", "Visa Sponsorship"],
                        "job_types": ["Full time"],
                        "location": "Berlin, Germany",
                        "created_at": 1765000000,
                    },
                    {
                        "slug": "marketing-2",
                        "company_name": "BrandCo",
                        "title": "Marketing Lead",
                        "description": "<p>Growth role</p>",
                        "remote": True,
                        "url": "https://www.arbeitnow.com/view/marketing-2",
                        "tags": ["Marketing"],
                        "job_types": ["Full time"],
                        "location": "Munich, Germany",
                        "created_at": 1765000000,
                    },
                ]
            },
        )

    async with _mock_client(handler) as client:
        jobs = await ArbeitnowConnector().fetch_jobs(client, query="backend", limit=10)

    assert len(jobs) == 1
    assert jobs[0].visa_sponsored is True
    assert jobs[0].country == "Germany"
    assert jobs[0].is_remote is False


async def test_remoteok_connector_skips_legal_header():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {"legal": "RemoteOK API terms"},
                {
                    "id": "999",
                    "slug": "ai-engineer",
                    "company": "NeuralOps",
                    "position": "AI Platform Engineer",
                    "tags": ["ai", "nextjs"],
                    "description": "<div>Work globally</div>",
                    "location": "Worldwide",
                    "salary_min": 130000,
                    "salary_max": 170000,
                    "date": "2026-12-10T00:00:00+00:00",
                    "apply_url": "https://remoteok.com/apply/999",
                },
            ],
        )

    async with _mock_client(handler) as client:
        jobs = await RemoteOKConnector().fetch_jobs(client, limit=10)

    assert len(jobs) == 1
    assert jobs[0].salary_text == "$130,000 - $170,000"
    assert jobs[0].apply_url == "https://remoteok.com/apply/999"


async def test_greenhouse_lever_and_ashby_connectors():
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "greenhouse.io" in url:
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 55,
                            "title": "Staff Backend Engineer",
                            "absolute_url": "https://boards.greenhouse.io/stripe/jobs/55",
                            "location": {"name": "Remote - Ireland"},
                            "updated_at": "2026-12-15T12:00:00Z",
                            "content": "&lt;p&gt;Build payment APIs&lt;/p&gt;",
                            "departments": [{"name": "Engineering"}],
                        }
                    ]
                },
            )
        if "lever.co" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "lv-1",
                        "text": "Full Stack Engineer",
                        "applyUrl": "https://jobs.lever.co/spotify/lv-1/apply",
                        "createdAt": 1765000000000,
                        "workplaceType": "remote",
                        "categories": {"location": "Stockholm, Sweden", "commitment": "Full-time", "team": "Core"},
                        "descriptionPlain": "Build audio apps",
                    }
                ],
            )
        if "ashbyhq.com" in url:
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": "ash-1",
                            "title": "Product Engineer",
                            "location": "San Francisco, USA",
                            "employmentType": "FullTime",
                            "isRemote": True,
                            "applyUrl": "https://jobs.ashbyhq.com/linear/ash-1/application",
                            "publishedAt": "2026-12-18T08:00:00Z",
                            "descriptionPlain": "Craft fast tools",
                            "department": "Product",
                        }
                    ]
                },
            )
        return httpx.Response(404, text=json.dumps({"error": "not found"}))

    async with _mock_client(handler) as client:
        gh_jobs = await GreenhouseConnector().fetch_jobs(client, portal_slug="stripe")
        lv_jobs = await LeverConnector().fetch_jobs(client, portal_slug="spotify")
        ash_jobs = await AshbyConnector().fetch_jobs(client, portal_slug="linear")

    assert gh_jobs[0].company == "Stripe"
    assert gh_jobs[0].description == "Build payment APIs"
    assert gh_jobs[0].is_remote is True

    assert lv_jobs[0].company == "Spotify"
    assert lv_jobs[0].country == "Sweden"
    assert lv_jobs[0].is_remote is True

    assert ash_jobs[0].company == "Linear"
    assert ash_jobs[0].country == "USA"

    with pytest.raises(ValueError):
        async with _mock_client(handler) as client:
            await GreenhouseConnector().fetch_jobs(client, portal_slug="")

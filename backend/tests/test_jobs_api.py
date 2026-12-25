"""Integration tests for sources, job sync deduplication, and job search endpoints."""

import httpx

from app.services.job_sync_service import sync_sources


def test_sources_crud_and_validation(client):
    connectors_resp = client.get("/api/v1/sources/connectors")
    assert connectors_resp.status_code == 200
    assert len(connectors_resp.json()) == 6

    list_resp = client.get("/api/v1/sources")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 5  # Default seeded sources

    # Missing portal_slug for company portal should fail
    bad_resp = client.post(
        "/api/v1/sources",
        json={"name": "Cloudflare", "connector_type": "greenhouse", "portal_slug": ""},
    )
    assert bad_resp.status_code == 400

    # Valid company portal creation
    create_resp = client.post(
        "/api/v1/sources",
        json={"name": "Cloudflare Careers", "connector_type": "greenhouse", "portal_slug": "cloudflare"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["portal_slug"] == "cloudflare"
    assert created["source_kind"] == "company_portal"

    # Duplicate slug should return 409
    dup_resp = client.post(
        "/api/v1/sources",
        json={"name": "Cloudflare Again", "connector_type": "greenhouse", "portal_slug": "cloudflare"},
    )
    assert dup_resp.status_code == 409

    # Disable source
    patch_resp = client.patch(f"/api/v1/sources/{created['id']}", json={"enabled": False})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["enabled"] is False


async def test_sync_deduplication_and_job_filtering(client, db_session):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "remotive.com" in url:
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 1,
                            "url": "https://remotive.com/jobs/1",
                            "title": "Python FastAPI Developer",
                            "company_name": "GlobalSoft",
                            "category": "Backend",
                            "tags": ["python", "fastapi"],
                            "job_type": "full_time",
                            "publication_date": "2026-12-10T10:00:00Z",
                            "candidate_required_location": "Worldwide",
                            "salary": "$110k",
                            "description": "<p>Remote backend role</p>",
                        }
                    ]
                },
            )
        if "arbeitnow.com" in url:
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "slug": "de-role-1",
                            "company_name": "BerlinLabs",
                            "title": "ML Engineer",
                            "description": "<p>Visa sponsorship available</p>",
                            "remote": False,
                            "url": "https://www.arbeitnow.com/view/de-role-1",
                            "tags": ["ML", "Visa Sponsorship"],
                            "job_types": ["Full-time"],
                            "location": "Berlin, Germany",
                            "created_at": 1765000000,
                        }
                    ]
                },
            )
        if "remoteok.com" in url:
            return httpx.Response(200, json=[{"legal": "ok"}])
        if "greenhouse.io" in url:
            return httpx.Response(200, json={"jobs": []})
        if "ashbyhq.com" in url:
            return httpx.Response(200, json={"jobs": []})
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_http:
        first_sync = await sync_sources(db_session, limit_per_source=10, http_client=mock_http)
        assert first_sync.total_fetched == 2
        assert first_sync.total_inserted == 2
        assert first_sync.total_updated == 0

        # Syncing a second time updates instead of duplicating
        second_sync = await sync_sources(db_session, limit_per_source=10, http_client=mock_http)
        assert second_sync.total_fetched == 2
        assert second_sync.total_inserted == 0
        assert second_sync.total_updated == 2

    # Query via API - verify interleaved ordering across sources
    all_jobs = client.get("/api/v1/jobs").json()
    assert all_jobs["total"] == 2
    assert {item["connector_type"] for item in all_jobs["items"]} == {"remotive", "arbeitnow"}

    visa_jobs = client.get("/api/v1/jobs?visa_sponsored=true&country=Germany").json()
    assert visa_jobs["total"] == 1
    assert visa_jobs["items"][0]["company"] == "BerlinLabs"

    remote_python = client.get("/api/v1/jobs?q=FastAPI&is_remote=true").json()
    assert remote_python["total"] == 1
    job_id = remote_python["items"][0]["id"]

    detail = client.get(f"/api/v1/jobs/{job_id}")
    assert detail.status_code == 200
    assert detail.json()["title"] == "Python FastAPI Developer"

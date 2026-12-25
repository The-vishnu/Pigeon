"""Health endpoint tests."""


def test_health_endpoint(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert set(data["available_connectors"]) == {
        "remotive",
        "arbeitnow",
        "remoteok",
        "greenhouse",
        "lever",
        "ashby",
    }

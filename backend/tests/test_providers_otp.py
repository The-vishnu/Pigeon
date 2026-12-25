"""Tests for third-party job providers and Redis OTP verification flow."""


def test_third_party_providers_otp_flow(client):
    # List catalog
    list_resp = client.get("/api/v1/providers")
    assert list_resp.status_code == 200
    providers = list_resp.json()
    keys = {p["provider_key"] for p in providers}
    assert {"remoteok", "wellfound", "remotive", "arbeitnow", "linkedin"}.issubset(keys)

    # Request OTP for Wellfound
    req_resp = client.post(
        "/api/v1/providers/wellfound/otp/request",
        json={"identifier": "candidate@example.com"},
    )
    assert req_resp.status_code == 200
    req_data = req_resp.json()
    assert req_data["provider_key"] == "wellfound"
    assert req_data["expires_in_seconds"] == 300
    assert req_data["dev_otp_code"] is not None
    otp_code = req_data["dev_otp_code"]

    # Wrong OTP fails
    bad_verify = client.post(
        "/api/v1/providers/wellfound/otp/verify",
        json={"identifier": "candidate@example.com", "otp_code": "000000"},
    )
    assert bad_verify.status_code == 400

    # Correct OTP connects provider
    ok_verify = client.post(
        "/api/v1/providers/wellfound/otp/verify",
        json={"identifier": "candidate@example.com", "otp_code": otp_code},
    )
    assert ok_verify.status_code == 200
    verified = ok_verify.json()["provider"]
    assert verified["connection_status"] == "connected"
    assert verified["account_identifier"] == "candidate@example.com"

    # Disconnect resets state
    disc = client.delete("/api/v1/providers/wellfound/disconnect")
    assert disc.status_code == 200
    assert disc.json()["connection_status"] == "disconnected"


def test_workspace_integrations_gmail_github_slack(client):
    list_resp = client.get("/api/v1/integrations")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert [item["provider_key"] for item in items] == ["gmail", "github", "slack"]

    req = client.post("/api/v1/integrations/github/otp/request", json={"identifier": "octocat"})
    assert req.status_code == 200
    otp = req.json()["dev_otp_code"]

    ver = client.post(
        "/api/v1/integrations/github/otp/verify",
        json={"identifier": "octocat", "otp_code": otp},
    )
    assert ver.status_code == 200
    assert ver.json()["provider"]["connection_status"] == "connected"

    disc = client.delete("/api/v1/integrations/github/disconnect")
    assert disc.status_code == 200
    assert disc.json()["connection_status"] == "disconnected"

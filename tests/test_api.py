import pytest
from fastapi.testclient import TestClient

from backend.app.main import VERSION, app

client = TestClient(app)
FULL_TRIP = {"origin": "Denver", "destination": "Vail"}


def test_health_and_cors():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "fogguard", "version": VERSION}

    headers = {
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    }
    preflight = client.options("/api/routes/plan", headers=headers)
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == headers["Origin"]
    rejected = client.options(
        "/api/routes/plan", headers={**headers, "Origin": "https://unlisted.example"}
    )
    assert rejected.status_code == 400


def test_overview_is_labeled_development_data():
    response = client.get("/api/overview")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "development_sample"
    assert payload["weather"]["visibility_mi"] == 0.8
    assert {alert["id"] for alert in payload["alerts"]} == {"fog", "ice", "wind"}


def test_route_geometry_reverses_and_subsegments_filter_alerts():
    outbound = client.post("/api/routes/plan", json=FULL_TRIP)
    inbound = client.post("/api/routes/plan", json={"origin": "Vail", "destination": "Denver"})
    assert outbound.status_code == inbound.status_code == 200
    first, second = outbound.json(), inbound.json()
    assert first["source"] == "development_sample"
    assert first["distance_mi"] == second["distance_mi"] == 98
    assert first["waypoints"] == second["waypoints"][::-1]
    short = client.post("/api/routes/plan", json={"origin": "Denver", "destination": "Georgetown"})
    assert short.status_code == 200
    assert short.json()["alerts"] == []


@pytest.mark.parametrize("endpoint", ["/api/routes/plan", "/api/risk/analyze"])
def test_travel_validation(endpoint):
    assert client.post(endpoint, json={"origin": "Vail", "destination": "Vail"}).status_code == 422
    assert client.post(endpoint, json={"origin": "Boulder", "destination": "Vail"}).status_code == 422
    assert client.post(endpoint, json={**FULL_TRIP, "prediction": True}).status_code == 422


def test_risk_summary_uses_only_segment_observations():
    full = client.post("/api/risk/analyze", json=FULL_TRIP)
    assert full.status_code == 200
    assert full.json()["highest_sample_severity"] == "high"
    short = client.post("/api/risk/analyze", json={"origin": "Silverthorne", "destination": "Vail"})
    assert short.status_code == 200
    assert short.json()["highest_sample_severity"] == "moderate"
    assert [alert["id"] for alert in short.json()["observations"]] == ["ice"]
    clear = client.post("/api/risk/analyze", json={"origin": "Denver", "destination": "Idaho Springs"})
    assert clear.json()["highest_sample_severity"] is None


@pytest.mark.parametrize("hours", [6, 12, 24])
def test_analytics_windows(hours):
    response = client.get("/api/analytics", params={"hours": hours})
    assert response.status_code == 200
    result = response.json()
    assert result["hours"] == len(result["visibility"]) == hours
    timestamps = [point["observed_at"] for point in result["visibility"]]
    assert timestamps == sorted(set(timestamps))
    assert timestamps[-1] == result["observed_at"]
    assert client.get("/api/analytics?hours=8").status_code == 422


def test_assistant_validates_without_inventing_a_response():
    assert client.post("/api/assistant/chat", json={"message": "   "}).status_code == 422
    assert client.post("/api/assistant/chat", json={"message": "x" * 601}).status_code == 422
    response = client.post("/api/assistant/chat", json={"message": "How is Vail Pass?"})
    assert response.status_code == 501
    assert "unavailable until Amazon Bedrock is configured" in response.json()["detail"]
    schema = client.get("/openapi.json").json()
    assert "501" in schema["paths"]["/api/assistant/chat"]["post"]["responses"]

from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.errors import ServiceUnavailable
from backend.app.services.route_analysis import RouteAnalysisService
from backend.app.services.route_forecast import RouteForecastService
from backend.app.services.routing import RoutingService
from backend.app.services.warnings import WarningService
from backend.app.services.weather import FIELDS


class KnownProbabilities:
    def __init__(self):
        self.calls = []

    def probabilities_for_hours(self, hours):
        self.calls.append(hours)
        return "test-model", [0.6 if hour.relative_humidity_pct > 90 else 0.005 for hour in hours]


def osrm_payload():
    paths = []
    for index, distance in enumerate([28000, 32000]):
        paths.append({
            "distance": distance,
            "duration": 1800 + index * 300,
            "geometry": {"type": "LineString", "coordinates": [
                [-105.029, 39.761], [-105.24, 39.72 - index * 0.08], [-105.514, 39.741],
            ]},
            "legs": [{"annotation": {"distance": [distance / 2, distance / 2], "duration": [500, 1300 + index * 300]}}],
        })
    return {"code": "Ok", "routes": paths}


@pytest.fixture
def route_backends():
    first_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    upstream = {"osrm": 0, "weather": 0, "warnings": 0, "route_code": "Ok", "no_weather": False}
    prediction = KnownProbabilities()

    def handle(request):
        host = request.url.host
        if host == "osrm.example":
            upstream["osrm"] += 1
            assert request.url.params["alternatives"] == "2"
            if upstream["route_code"] != "Ok":
                return httpx.Response(400, json={"code": upstream["route_code"]})
            return httpx.Response(200, json=osrm_payload())
        if host == "forecast.example":
            upstream["weather"] += 1
            if upstream["no_weather"]:
                return httpx.Response(429)
            count = len(request.url.params["latitude"].split(","))
            assert count >= 1
            return httpx.Response(200, json=[{
                "utc_offset_seconds": 0,
                "hourly_units": {"time": "unixtime", **{key: value[1] for key, value in FIELDS.items()}},
                "hourly": {
                    "time": [int((first_hour + timedelta(hours=i)).timestamp()) for i in range(7)],
                    "temperature_2m": [1.0] * 7, "relative_humidity_2m": [98, 98, 70, 70, 70, 70, 70],
                    "dew_point_2m": [0.5] * 7, "wind_speed_10m": [35] * 7, "precipitation": [0] * 7,
                    "visibility": [300, 300, 16000, 16000, 16000, 16000, 16000],
                },
            } for _ in range(count)])
        upstream["warnings"] += 1
        return httpx.Response(200, json={"features": [{"properties": {
            "event": "Dense Fog Advisory", "severity": "Moderate", "headline": "Fixture advisory",
            "onset": (first_hour - timedelta(hours=1)).isoformat(),
            "ends": (first_hour + timedelta(hours=2)).isoformat(),
        }}]})

    with TestClient(app) as client:
        transport = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        routing = RoutingService(transport, "https://osrm.example/route/v1/driving")
        app.state.routing = routing
        app.state.route_analysis = RouteAnalysisService(
            routing, RouteForecastService(transport, "https://forecast.example/v1/forecast", ttl=600),
            WarningService(transport, "https://warnings.example/alerts/active", "FogGuard test"), prediction,
        )
        yield client, upstream, prediction, first_hour
        client.portal.call(transport.aclose)


def test_alternatives_and_departures_use_actual_response_geometry_and_eta_batches(route_backends):
    client, upstream, prediction, first_hour = route_backends
    endpoints = {"origin": "Denver", "destination": "Idaho Springs"}
    alternatives = client.get("/api/routes/alternatives", params=endpoints)
    assert alternatives.status_code == 200
    assert [route["distance_km"] for route in alternatives.json()["routes"]] == [28, 32]
    response = client.post("/api/routes/analyze", json={
        **endpoints, "departure_at": first_hour.isoformat(), "offsets_hours": [0, 3],
    })
    assert response.status_code == 200, response.text
    routes = response.json()["routes"]
    assert routes[0]["geometry"] == alternatives.json()["routes"][0]["geometry"]
    assert len(routes) == 2
    for route in routes:
        first, later = route["departures"]
        assert first["score"] == 94
        assert later["score"] == 6
        assert first["highest_risk_segment"] == 1
        assert "88 points lower" in later["explanation"]
        assert first["segments"][0]["forecast"]["visibility_m"] == 300
        assert first["segments"][0]["weather_source"] == "open_meteo"
        assert first["segments"][0]["model_version"] == "test-model"
        assert first["segments"][0]["warnings"][0]["event"] == "Dense Fog Advisory"
        assert later["segments"][0]["warnings"] == []
    assert upstream["osrm"] == 1
    assert upstream["weather"] == 1
    assert len(prediction.calls) == 1


def test_forecast_outage_keeps_route_but_withholds_risk(route_backends):
    client, upstream, _, first_hour = route_backends
    upstream["no_weather"] = True
    response = client.post("/api/routes/analyze", json={
        "origin": "Denver", "destination": "Vail", "departure_at": first_hour.isoformat(),
    })
    assert response.status_code == 200
    window = response.json()["routes"][0]["departures"][0]
    assert window["data_quality"] == "insufficient"
    assert window["score"] is None
    assert window["highest_risk_segment"] is None
    assert window["segments"][0]["forecast"] is None


def test_model_outage_does_not_become_zero_risk(route_backends):
    client, _, prediction, first_hour = route_backends

    def unavailable(_hours):
        raise ServiceUnavailable("model_unavailable", "Model unavailable in this test.")

    prediction.probabilities_for_hours = unavailable
    response = client.post("/api/routes/analyze", json={
        "origin": "Denver", "destination": "Vail", "departure_at": first_hour.isoformat(),
    })
    assert response.status_code == 200
    window = response.json()["routes"][0]["departures"][0]
    assert window["score"] is None
    assert window["segments"][0]["forecast"] is not None
    assert "Fog model probability" in window["segments"][0]["risk"]["missing_inputs"]


def test_route_errors_and_validation(route_backends):
    client, upstream, _, _ = route_backends
    endpoints = {"origin": "Denver", "destination": "Vail"}
    upstream["route_code"] = "NoRoute"
    response = client.get("/api/routes/alternatives", params=endpoints)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "no_route"
    assert client.get("/api/routes/alternatives", params={"origin": "Denver", "destination": "unknown"}).status_code == 422
    assert client.post("/api/routes/analyze", json={**endpoints, "offsets_hours": [0, 0]}).status_code == 422

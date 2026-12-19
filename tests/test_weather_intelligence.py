from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import weather
from backend.app.services.prediction import PredictionService
from backend.app.services.weather import ForecastService
from ml.features import FEATURES


def payload():
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=2)
    values = {
        "temperature_2m": [0.5, 1.0],
        "relative_humidity_2m": [99.0, None],
        "dew_point_2m": [0.4, 0.9],
        "wind_speed_10m": [3.0, 4.0],
        "precipitation": [0.0, 0.0625],
        "visibility": [200.0, 1000.0],
    }
    return {
        "utc_offset_seconds": 0,
        "hourly_units": {"time": "unixtime", **{field: details[1] for field, details in weather.FIELDS.items()}},
        "hourly": {"time": [int(start.timestamp()), int(start.timestamp()) + 3600], **values},
    }


@pytest.fixture
def backend(monkeypatch):
    upstream = {"payload": payload(), "status": 200, "calls": 0, "clock": 2.0}

    def respond(request):
        upstream["calls"] += 1
        params = request.url.params
        assert set(params["hourly"].split(",")) == set(weather.FIELDS)
        assert params["timezone"] == "GMT"
        assert params["timeformat"] == "unixtime"
        return httpx.Response(upstream["status"], json=upstream["payload"])

    monkeypatch.setattr(weather, "monotonic", lambda: upstream["clock"])
    with TestClient(app) as client:
        weather_http = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        app.state.weather = ForecastService(weather_http, "https://weather.example/forecast", ttl=60)
        yield client, upstream
        client.portal.call(weather_http.aclose)


def test_forecast_is_labeled_and_leaves_missing_values_null(backend):
    client, upstream = backend
    response = client.get("/api/weather/forecast?station=EGE")
    assert response.status_code == 200
    forecast = response.json()
    assert forecast["data_kind"] == "forecast"
    assert forecast["source"] == "open_meteo"
    assert forecast["station"]["code"] == "EGE"
    assert forecast["hours"][0]["visibility_m"] == 200
    assert forecast["hours"][1]["relative_humidity_pct"] is None
    assert client.get("/api/weather/forecast?station=EGE").json() == forecast
    assert upstream["calls"] == 1
    assert client.get("/api/weather/forecast?station=OTHER").status_code == 422


def test_expired_cache_does_not_mask_provider_outage(backend):
    client, upstream = backend
    assert client.get("/api/weather/forecast").status_code == 200
    upstream["status"] = 429
    upstream["clock"] += 61
    unavailable = client.get("/api/weather/forecast")
    assert unavailable.status_code == 503
    assert unavailable.json()["detail"]["code"] == "weather_unavailable"
    upstream["status"] = 200
    assert client.get("/api/weather/forecast").status_code == 200
    assert upstream["calls"] == 3


def test_invalid_provider_payload_and_omitted_field(backend):
    client, upstream = backend
    upstream["payload"]["hourly"]["visibility"] = [10]
    invalid = client.get("/api/weather/forecast")
    assert invalid.status_code == 503
    assert invalid.json()["detail"]["code"] == "weather_invalid"
    del upstream["payload"]["hourly"]["visibility"]
    restored = client.get("/api/weather/forecast")
    assert restored.status_code == 200
    assert restored.json()["hours"][0]["visibility_m"] is None


def test_real_model_endpoint_and_prediction(backend):
    client, _ = backend
    info_response = client.get("/api/predict/model-info")
    assert info_response.status_code == 200
    info = info_response.json()
    assert set(info["candidates"]) == {"random_forest", "xgboost"}
    assert info["splits"]["test"]["fog_events"] > 0
    assert {row["feature"] for row in info["feature_importance"]} == set(FEATURES)
    forecast = client.get("/api/weather/forecast").json()
    hour = forecast["hours"][0]["valid_at"]
    prediction = client.post("/api/predict/fog", json={"station": "DEN", "valid_at": hour})
    assert prediction.status_code == 200
    result = prediction.json()
    assert result["forecast"] == forecast["hours"][0]
    assert result["model_version"] == info["version"]
    assert 0 <= result["fog_probability"] <= 1
    explanation = result["explanation"]
    assert len(explanation["contributions"]) == len(FEATURES)
    assert explanation["raw_score"] == pytest.approx(
        explanation["base_score"] + sum(row["shap_value"] for row in explanation["contributions"])
    )
    assert "visibility_m" not in FEATURES


def test_prediction_requires_inputs_and_hour_in_forecast(backend):
    client, upstream = backend
    times = upstream["payload"]["hourly"]["time"]
    hour = datetime.fromtimestamp(times[1], timezone.utc)
    missing = client.post("/api/predict/fog", json={"station": "DEN", "valid_at": hour.isoformat()})
    assert missing.status_code == 503
    assert missing.json()["detail"]["code"] == "insufficient_data"
    assert missing.json()["detail"]["missing_fields"] == ["Relative humidity"]
    nonexistent = client.post("/api/predict/fog", json={
        "station": "DEN", "valid_at": (hour + timedelta(days=2)).isoformat(),
    })
    assert nonexistent.status_code == 422
    assert nonexistent.json()["detail"]["code"] == "forecast_hour_unavailable"
    unaligned = client.post("/api/predict/fog", json={
        "station": "DEN", "valid_at": (hour + timedelta(minutes=5)).isoformat(),
    })
    assert unaligned.status_code == 422


def test_missing_model_does_not_return_a_prediction(backend, tmp_path):
    client, upstream = backend
    app.state.prediction = PredictionService(tmp_path / "missing.joblib")
    model = client.get("/api/predict/model-info")
    assert model.status_code == 503
    hour = datetime.fromtimestamp(upstream["payload"]["hourly"]["time"][0], timezone.utc)
    result = client.post("/api/predict/fog", json={"station": "DEN", "valid_at": hour.isoformat()})
    assert result.status_code == 503
    assert result.json()["detail"]["code"] == "model_unavailable"
    assert client.get("/api/weather/forecast").status_code == 200

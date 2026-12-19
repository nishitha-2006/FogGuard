from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.risk_engine import calculate, category
from backend.app.route_intelligence import OfficialWarning, RiskInputs
from backend.app.services.routing import OSRMRoute, route_track
from backend.app.services.segments import divide_route

NOW = datetime(2026, 12, 18, 16, tzinfo=timezone.utc)


def scored_inputs(**overrides):
    fields = {
        "expected_at": NOW + timedelta(hours=1), "forecast_at": NOW + timedelta(hours=1),
        "forecast_retrieved_at": NOW - timedelta(minutes=2), "visibility_m": 500,
        "fog_probability": 0.20, "precipitation_mm": 2.5, "wind_speed_kmh": 45,
        "warning_status": "available", "warnings_retrieved_at": NOW,
    }
    return RiskInputs(**{**fields, **overrides})


def test_scoring_thresholds_and_visible_contributions():
    result = calculate(scored_inputs(), NOW)
    assert result.score == 84
    assert result.category == "very_high"
    assert result.data_quality == "complete"
    assert {factor.key: factor.points for factor in result.factors} == {
        "visibility": 40, "fog": 20, "precipitation": 12, "wind": 12, "official_warning": 0,
    }
    assert [category(score) for score in [0, 19, 20, 44, 45, 69, 70, 100, None]] == [
        "low", "low", "elevated", "elevated", "high", "high", "very_high", "very_high", "unrated",
    ]


@pytest.mark.parametrize("overrides", [
    {"visibility_m": None}, {"fog_probability": None}, {"wind_speed_kmh": None}, {"precipitation_mm": None},
    {"forecast_retrieved_at": NOW - timedelta(minutes=16)}, {"forecast_at": NOW},
])
def test_missing_or_stale_core_data_is_unrated(overrides):
    result = calculate(scored_inputs(**overrides), NOW)
    assert result.score is None
    assert result.category == "unrated"
    assert result.data_quality == "insufficient"
    assert result.missing_inputs


def test_warning_feed_outage_is_a_lower_bound_and_never_zero_points_for_an_unknown_feed():
    result = calculate(scored_inputs(warning_status="outside_coverage", warnings_retrieved_at=None), NOW)
    assert result.score == 84
    assert result.data_quality == "partial"
    assert result.warning_freshness.status == "outside_coverage"
    assert all(factor.key != "official_warning" for factor in result.factors)


def test_warning_scoring_checks_relevance_validity_and_saturates():
    valid = OfficialWarning(
        event="Blizzard Warning", severity="Severe", headline="Fixture", starts_at=NOW,
        ends_at=NOW + timedelta(hours=2),
    )
    weaker = valid.model_copy(update={"event": "Dense Fog Advisory"})
    irrelevant = valid.model_copy(update={"event": "Red Flag Warning"})
    result = calculate(scored_inputs(warnings=[valid, weaker, irrelevant]), NOW)
    assert result.score == 100
    assert next(factor for factor in result.factors if factor.key == "official_warning").points == 30
    expired = calculate(scored_inputs(warnings=[valid], expected_at=valid.ends_at, forecast_at=valid.ends_at), NOW)
    assert expired.score == 84


def test_segmentation_preserves_geometry_and_uses_nonuniform_osrm_timing():
    route = OSRMRoute.model_validate({
        "distance": 60000, "duration": 3600,
        "geometry": {"coordinates": [[-105.0, 39.7], [-105.4, 39.7], [-105.8, 39.7]]},
        "legs": [{"annotation": {"distance": [30000, 30000], "duration": [600, 3000]}}],
    })
    track = route_track(route, 0)
    layout = divide_route(track)
    assert track.route.timing == "osrm_annotations"
    assert [(segment.start_km, segment.end_km) for segment in layout] == [(0, 20), (20, 40), (40, 60)]
    assert [segment.expected_offset_minutes for segment in layout] == pytest.approx([10 / 3, 10, 130 / 3])
    assert layout[0].geometry[0] == track.route.geometry[0]
    assert layout[-1].geometry[-1] == track.route.geometry[-1]
    assert layout[0].geometry[-1] == layout[1].geometry[0]
    assert layout[1].geometry[-1] == layout[2].geometry[0]

    fallback = divide_route(route_track(route.model_copy(update={"legs": []}), 0))
    assert [segment.expected_offset_minutes for segment in fallback] == pytest.approx([10, 30, 50])


def test_risk_api_returns_the_same_rules():
    live = datetime.now(timezone.utc)
    payload = scored_inputs(expected_at=live, forecast_at=live, forecast_retrieved_at=live,
                            warnings_retrieved_at=live).model_dump(mode="json")
    client = TestClient(app)
    response = client.post("/api/risk/calculate", json=payload)
    assert response.status_code == 200
    assert response.json()["score"] == 84
    assert client.post("/api/risk/calculate", json={**payload, "fog_probability": 1.1}).status_code == 422

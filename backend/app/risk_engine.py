"""Deterministic route risk rules. No provider, model or LLM calls occur here."""

from datetime import datetime, timedelta

from .route_intelligence import Freshness, OfficialWarning, RiskCategory, RiskFactor, RiskInputs, SegmentRisk

MAX_INPUT_AGE = timedelta(minutes=15)
MAX_FORECAST_OFFSET = timedelta(minutes=30)
TRAVEL_WARNING_TERMS = ("fog", "snow", "winter", "blizzard", "ice storm", "freezing", "wind", "flood", "thunderstorm", "tornado")
WARNING_POINTS = {"warning": 30, "advisory": 18, "watch": 10}


def category(score: int | None) -> RiskCategory:
    if score is None:
        return "unrated"
    if score >= 70:
        return "very_high"
    if score >= 45:
        return "high"
    if score >= 20:
        return "elevated"
    return "low"


def freshness(retrieved: datetime | None, evaluated_at: datetime) -> Freshness:
    if retrieved is None:
        return Freshness(status="unavailable", retrieved_at=None, age_minutes=None)
    age = evaluated_at - retrieved
    return Freshness(
        status="fresh" if timedelta(0) <= age <= MAX_INPUT_AGE else "stale",
        retrieved_at=retrieved,
        age_minutes=round(age.total_seconds() / 60, 2),
    )


def active_warnings(warnings: list[OfficialWarning], eta: datetime) -> list[OfficialWarning]:
    return [alert for alert in warnings if alert.starts_at <= eta < alert.ends_at]


def warning_points(alert: OfficialWarning) -> int:
    event = alert.event.casefold()
    if not any(term in event for term in TRAVEL_WARNING_TERMS):
        return 0
    return next((points for suffix, points in WARNING_POINTS.items() if event.endswith(suffix)), 0)


def score_at_least(value, thresholds):
    return next((points for bound, points in thresholds if value >= bound), 0)


def calculate(inputs: RiskInputs, evaluated_at: datetime) -> SegmentRisk:
    weather = freshness(inputs.forecast_retrieved_at, evaluated_at)
    warnings = freshness(inputs.warnings_retrieved_at, evaluated_at)
    if inputs.warning_status != "available":
        status = "outside_coverage" if inputs.warning_status == "outside_coverage" else "unavailable"
        warnings = warnings.model_copy(update={"status": status})

    missing = []
    factors = []
    valid_hour = inputs.forecast_at is not None and abs(inputs.forecast_at - inputs.expected_at) <= MAX_FORECAST_OFFSET
    if weather.status != "fresh" or not valid_hour:
        missing.append("Fresh forecast for the segment ETA")
    else:
        visibility = inputs.visibility_m
        fog = inputs.fog_probability
        wind = inputs.wind_speed_kmh
        rain = inputs.precipitation_mm

        if visibility is None:
            missing.append("Forecast visibility")
        else:
            points = next((points for bound, points in [(200, 50), (500, 40), (1000, 30), (3000, 15)] if visibility <= bound), 0)
            factors.append(RiskFactor(key="visibility", label="Forecast visibility", points=points, detail=f"{visibility:g} m"))
        if fog is None:
            missing.append("Fog model probability")
        else:
            points = score_at_least(fog, [(0.50, 30), (0.20, 20), (0.05, 10)])
            factors.append(RiskFactor(key="fog", label="Fog model probability", points=points, detail=f"{fog:.2%}"))
        if rain is None:
            missing.append("Forecast precipitation")
        else:
            points = score_at_least(rain, [(10, 20), (2.5, 12)]) or (5 if rain > 0 else 0)
            factors.append(RiskFactor(key="precipitation", label="Preceding-hour precipitation", points=points, detail=f"{rain:g} mm"))
        if wind is None:
            missing.append("Forecast wind")
        else:
            points = score_at_least(wind, [(65, 20), (45, 12), (30, 6)])
            factors.append(RiskFactor(key="wind", label="Forecast sustained wind", points=points, detail=f"{wind:g} km/h"))

    core_missing = bool(missing)
    if warnings.status != "fresh":
        missing.append("Fresh official warning coverage")
    else:
        relevant = active_warnings(inputs.warnings, inputs.expected_at)
        scored = max(relevant, key=warning_points, default=None)
        points = warning_points(scored) if scored else 0
        detail = scored.event if points else "No scored active warnings in the current feed for this ETA"
        factors.append(RiskFactor(key="official_warning", label="Official warning", points=points, detail=detail))

    score = None if core_missing else min(100, sum(item.points for item in factors))
    return SegmentRisk(
        score=score,
        category=category(score),
        data_quality="insufficient" if core_missing else "partial" if missing else "complete",
        factors=sorted(factors, key=lambda item: item.points, reverse=True),
        missing_inputs=missing,
        weather_freshness=weather,
        warning_freshness=warnings,
    )

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from ..intelligence import ForecastHour
from ..risk_engine import MAX_FORECAST_OFFSET, active_warnings, calculate, category
from ..route_intelligence import (
    AnalysisRequest, AnalyzedRoute, DepartureAssessment, RiskInputs, RouteAnalysis,
    RouteGeometry, RouteSegment, SegmentAssessment,
)
from .errors import ServiceUnavailable
from .prediction import PredictionService
from .route_forecast import ForecastSnapshot, RouteForecastService, weather_key
from .routing import RoutingService
from .segments import divide_route
from .warnings import WarningService, WarningSnapshot, unavailable


@dataclass(frozen=True)
class SegmentForecast:
    segment: RouteSegment
    expected_at: datetime
    snapshot: ForecastSnapshot | None
    hour: ForecastHour | None
    warnings: WarningSnapshot

    @property
    def model_key(self):
        return (weather_key(self.segment.representative), self.hour.valid_at) if self.hour else None


def nearest_hour(snapshot: ForecastSnapshot | None, eta: datetime) -> ForecastHour | None:
    if snapshot is None or not snapshot.hours:
        return None
    closest = min(snapshot.hours, key=lambda hour: (abs(hour.valid_at - eta), hour.valid_at))
    return closest if abs(closest.valid_at - eta) <= MAX_FORECAST_OFFSET else None


def assess_segment(
    row: SegmentForecast, probability: float | None, version: str | None, evaluated: datetime
) -> SegmentAssessment:
    hour = row.hour
    retrieved = row.snapshot.retrieved_at if row.snapshot else None
    relevant = active_warnings(row.warnings.alerts, row.expected_at)
    risk = calculate(RiskInputs(
        expected_at=row.expected_at,
        forecast_at=hour.valid_at if hour else None,
        forecast_retrieved_at=retrieved,
        fog_probability=probability,
        visibility_m=hour.visibility_m if hour else None,
        wind_speed_kmh=hour.wind_speed_kmh if hour else None,
        precipitation_mm=hour.precipitation_mm if hour else None,
        warning_status=row.warnings.status,
        warnings_retrieved_at=row.warnings.retrieved_at,
        warnings=relevant,
    ), evaluated)
    return SegmentAssessment(
        segment_id=row.segment.id, expected_at=row.expected_at, forecast=hour,
        forecast_retrieved_at=retrieved, weather_source="open_meteo" if retrieved else None,
        fog_probability=probability, model_version=version if probability is not None else None,
        warnings=relevant, risk=risk,
    )


def summarize_window(
    route: RouteGeometry, offset: int, departure_at: datetime,
    segments: list[SegmentAssessment], baseline: DepartureAssessment | None,
) -> DepartureAssessment:
    scored = [segment for segment in segments if segment.risk.score is not None]
    highest = max(scored, key=lambda segment: segment.risk.score, default=None)
    complete_core = len(scored) == len(segments)
    partial_warnings = any(row.risk.data_quality == "partial" for row in segments)
    score = highest.risk.score if highest and complete_core else None

    if score is None:
        explanation = f"{len(segments) - len(scored)} of {len(segments)} segments lack a required fresh forecast or model input."
    else:
        drivers = [factor.label.lower() for factor in highest.risk.factors if factor.points > 0][:2]
        explanation = (
            f"Segment {highest.segment_id} sets the peak score, driven by {' and '.join(drivers)}."
            if drivers else "Forecast values stay within the lowest scoring bands across the route."
        )
        if partial_warnings:
            explanation += " Official warning coverage is incomplete. This score is a lower bound."
        if baseline and baseline.score is not None and baseline.data_quality == "complete" and not partial_warnings:
            delta = score - baseline.score
            if delta:
                direction = "higher" if delta > 0 else "lower"
                explanation = f"The peak score is {abs(delta)} points {direction} than the first departure. " + explanation
            else:
                explanation = "The peak score matches the first departure. " + explanation

    return DepartureAssessment(
        offset_hours=offset, departure_at=departure_at,
        arrival_at=departure_at + timedelta(minutes=route.duration_minutes),
        duration_minutes=route.duration_minutes, score=score, category=category(score),
        data_quality="insufficient" if score is None else "partial" if partial_warnings else "complete",
        highest_risk_segment=highest.segment_id if highest else None, explanation=explanation, segments=segments,
    )


class RouteAnalysisService:
    def __init__(
        self, routing: RoutingService, forecasts: RouteForecastService,
        warnings: WarningService, prediction: PredictionService,
    ):
        self.routing = routing
        self.forecasts = forecasts
        self.warnings = warnings
        self.prediction = prediction

    async def analyze(self, request: AnalysisRequest) -> RouteAnalysis:
        now = datetime.now(timezone.utc)
        start = request.departure_at or now
        if start < now:
            raise HTTPException(422, detail={
                "code": "departure_in_past", "message": "Choose a future departure time or use Now.",
            })
        routed = await self.routing.get(request)
        layouts = [divide_route(track) for track in routed.tracks]
        points = [segment.representative for layout in layouts for segment in layout]
        weather, warning_snapshots = await asyncio.gather(self.forecasts.get(points), self.warnings.get(points))

        rows_by_route = []
        model_hours = {}
        for layout in layouts:
            windows = []
            for offset in request.offsets_hours:
                departure = start + timedelta(hours=offset)
                rows = []
                for segment in layout:
                    key = weather_key(segment.representative)
                    snapshot = weather.get(key)
                    eta = departure + timedelta(minutes=segment.expected_offset_minutes)
                    hour = nearest_hour(snapshot, eta)
                    row = SegmentForecast(segment, eta, snapshot, hour, warning_snapshots.get(key) or unavailable())
                    rows.append(row)
                    if row.model_key:
                        model_hours[row.model_key] = hour
                windows.append((offset, departure, rows))
            rows_by_route.append(windows)

        probabilities = {}
        model_version = None
        if model_hours:
            try:
                model_version, estimates = await run_in_threadpool(
                    self.prediction.probabilities_for_hours, list(model_hours.values())
                )
                probabilities = dict(zip(model_hours, estimates))
            except ServiceUnavailable:
                pass

        evaluated = datetime.now(timezone.utc)
        routes = []
        for track, layout, windows in zip(routed.tracks, layouts, rows_by_route):
            departures = []
            for offset, departure, rows in windows:
                assessments = [
                    assess_segment(row, probabilities.get(row.model_key), model_version, evaluated)
                    for row in rows
                ]
                departures.append(summarize_window(
                    track.route, offset, departure, assessments, departures[0] if departures else None,
                ))
            routes.append(AnalyzedRoute(**track.route.model_dump(), segments=layout, departures=departures))
        return RouteAnalysis(
            routed_at=routed.options.retrieved_at, evaluated_at=evaluated,
            origin=routed.options.origin, destination=routed.options.destination, routes=routes,
        )

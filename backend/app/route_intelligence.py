from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from .intelligence import ForecastHour
from .schemas import Coordinate, InputModel


RiskCategory = Literal["low", "elevated", "high", "very_high", "unrated"]
Quality = Literal["complete", "partial", "insufficient"]
WarningStatus = Literal["available", "unavailable", "outside_coverage"]


class RouteInput(InputModel):
    origin: str = Field(min_length=2, max_length=100)
    destination: str = Field(min_length=2, max_length=100)


class AnalysisRequest(RouteInput):
    departure_at: AwareDatetime | None = None
    offsets_hours: list[int] = Field(default_factory=lambda: [0, 3, 6], min_length=1, max_length=5)

    @field_validator("offsets_hours")
    @classmethod
    def validate_offsets(cls, offsets: list[int]) -> list[int]:
        if len(set(offsets)) != len(offsets) or any(hour < 0 or hour > 24 for hour in offsets):
            raise ValueError("Choose unique departure offsets between 0 and 24 hours.")
        return sorted(offsets)


class PlacePoint(BaseModel):
    name: str
    coordinate: Coordinate


class RouteGeometry(BaseModel):
    id: str
    distance_km: float
    duration_minutes: float
    geometry: list[Coordinate]
    timing: Literal["osrm_annotations", "distance_proportional"]


class RouteOptions(BaseModel):
    source: Literal["osrm"] = "osrm"
    retrieved_at: AwareDatetime
    origin: PlacePoint
    destination: PlacePoint
    routes: list[RouteGeometry]


class OfficialWarning(BaseModel):
    event: str = Field(min_length=1, max_length=150)
    severity: str = Field(max_length=50)
    headline: str = Field(max_length=500)
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def validate_dates(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("A warning must end after it starts.")
        return self


class RiskInputs(InputModel):
    expected_at: AwareDatetime
    forecast_at: AwareDatetime | None = None
    forecast_retrieved_at: AwareDatetime | None = None
    fog_probability: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    visibility_m: float | None = Field(default=None, ge=0, le=1_000_000, allow_inf_nan=False)
    wind_speed_kmh: float | None = Field(default=None, ge=0, le=300, allow_inf_nan=False)
    precipitation_mm: float | None = Field(default=None, ge=0, le=350, allow_inf_nan=False)
    warning_status: WarningStatus = "unavailable"
    warnings_retrieved_at: AwareDatetime | None = None
    warnings: list[OfficialWarning] = Field(default_factory=list, max_length=100)


class RiskFactor(BaseModel):
    key: Literal["visibility", "fog", "precipitation", "wind", "official_warning"]
    label: str
    points: int
    detail: str


class Freshness(BaseModel):
    status: Literal["fresh", "stale", "unavailable", "outside_coverage"]
    retrieved_at: AwareDatetime | None
    age_minutes: float | None


class SegmentRisk(BaseModel):
    score: int | None
    category: RiskCategory
    data_quality: Quality
    factors: list[RiskFactor]
    missing_inputs: list[str]
    weather_freshness: Freshness
    warning_freshness: Freshness
    methodology: Literal["route-risk-v1"] = "route-risk-v1"


class RouteSegment(BaseModel):
    id: int
    start_km: float
    end_km: float
    expected_offset_minutes: float
    representative: Coordinate
    geometry: list[Coordinate]


class SegmentAssessment(BaseModel):
    segment_id: int
    expected_at: AwareDatetime
    forecast: ForecastHour | None
    weather_source: Literal["open_meteo"] | None
    forecast_retrieved_at: AwareDatetime | None
    fog_probability: float | None
    model_version: str | None
    warning_source: Literal["nws"] = "nws"
    warnings: list[OfficialWarning]
    risk: SegmentRisk


class DepartureAssessment(BaseModel):
    offset_hours: int
    departure_at: AwareDatetime
    arrival_at: AwareDatetime
    duration_minutes: float
    score: int | None
    category: RiskCategory
    data_quality: Quality
    highest_risk_segment: int | None
    explanation: str
    segments: list[SegmentAssessment]


class AnalyzedRoute(RouteGeometry):
    segments: list[RouteSegment]
    departures: list[DepartureAssessment]


class RouteAnalysis(BaseModel):
    source: Literal["osrm"] = "osrm"
    routed_at: AwareDatetime
    evaluated_at: AwareDatetime
    origin: PlacePoint
    destination: PlacePoint
    routes: list[AnalyzedRoute]

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Place(str, Enum):
    DENVER = "Denver"
    IDAHO_SPRINGS = "Idaho Springs"
    GEORGETOWN = "Georgetown"
    SILVERTHORNE = "Silverthorne"
    VAIL = "Vail"


class Severity(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["fogguard"] = "fogguard"
    version: str


class DevelopmentData(BaseModel):
    source: Literal["development_sample"] = "development_sample"
    observed_at: datetime


class Coordinate(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class ConditionAlert(BaseModel):
    id: str
    title: str
    location: str
    detail: str
    severity: Severity
    position: Coordinate


class Weather(BaseModel):
    visibility_mi: float
    temperature_f: int
    wind_mph: int
    wind_direction: str
    condition: str
    road_surface: str


class OverviewResponse(DevelopmentData):
    corridor: str
    weather: Weather
    alerts: list[ConditionAlert]


class RouteRequest(InputModel):
    origin: Place
    destination: Place

    @model_validator(mode="after")
    def different_places(self):
        if self.origin == self.destination:
            raise ValueError("Choose a destination different from your origin.")
        return self


class RouteResponse(DevelopmentData):
    origin: Place
    destination: Place
    corridor: str
    distance_mi: int
    waypoints: list[Coordinate]
    alerts: list[ConditionAlert]


class RiskResponse(DevelopmentData):
    origin: Place
    destination: Place
    highest_sample_severity: Severity | None
    observations: list[ConditionAlert]


class VisibilitySample(BaseModel):
    observed_at: datetime
    visibility_mi: float


class AnalyticsResponse(DevelopmentData):
    hours: Literal[6, 12, 24]
    visibility: list[VisibilitySample]


class AssistantRequest(InputModel):
    message: str = Field(min_length=3, max_length=600)


class AssistantResponse(BaseModel):
    detail: str

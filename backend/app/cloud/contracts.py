from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field

from ..route_intelligence import Quality, RouteInput, RiskCategory
from ..schemas import InputModel


class JourneyRequest(RouteInput):
    interval_minutes: Literal[15, 30, 60, 120] = 30
    threshold: int = Field(default=45, ge=1, le=100)
    escalation_delta: int = Field(default=15, ge=1, le=100)
    email_notifications: bool = True


class MonitorSnapshot(BaseModel):
    checked_at: AwareDatetime
    score: int | None
    category: RiskCategory
    quality: Quality
    highest_segment: int | None = None
    weather_source: str | None = None
    forecast_valid_at: AwareDatetime | None = None
    model_version: str | None = None
    explanation: str


class JourneyView(BaseModel):
    id: str
    origin: str
    destination: str
    active: bool
    threshold: int
    escalation_delta: int
    interval_minutes: int
    email_notifications: bool
    next_check_at: AwareDatetime | None
    latest: MonitorSnapshot | None


class NotificationView(BaseModel):
    id: str
    journey_id: str
    route: str
    created_at: AwareDatetime
    status: Literal["pending", "published", "in_app", "cancelled", "failed"]
    reason: str
    score: int
    previous_score: int | None
    quality: Quality
    highest_segment: int | None = None


class AgentRequest(InputModel):
    message: str = Field(min_length=3, max_length=600)
    history: list[Annotated[str, Field(min_length=3, max_length=600)]] = Field(default_factory=list, max_length=6)


class ToolEvidence(BaseModel):
    id: str
    tool: str
    title: str
    status: Literal["ok", "partial", "unavailable"]
    source: str
    message: str
    as_of: AwareDatetime | None = None
    details: dict = Field(default_factory=dict)


class AgentResult(BaseModel):
    status: Literal["answered", "partial", "unavailable", "clarify"]
    message: str
    evidence: list[ToolEvidence]
    model_id: str

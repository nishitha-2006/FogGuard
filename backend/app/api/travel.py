from fastapi import APIRouter, HTTPException

from ..scenario import CORRIDOR, OBSERVED_AT, route_section
from ..schemas import (
    AssistantRequest, AssistantResponse, RiskResponse, RouteRequest,
    RouteResponse, Severity,
)

router = APIRouter(tags=["Travel"])


@router.post("/routes/plan", response_model=RouteResponse)
def plan_route(request: RouteRequest):
    distance, points, alerts = route_section(request.origin, request.destination)
    return RouteResponse(
        observed_at=OBSERVED_AT,
        corridor=CORRIDOR,
        distance_mi=distance,
        waypoints=points,
        alerts=alerts,
        **request.model_dump(),
    )


@router.post("/risk/analyze", response_model=RiskResponse)
def analyze_risk(request: RouteRequest):
    _, _, alerts = route_section(request.origin, request.destination)
    rank = [Severity.LOW, Severity.MODERATE, Severity.HIGH]
    highest = max((alert.severity for alert in alerts), key=rank.index, default=None)
    return RiskResponse(
        observed_at=OBSERVED_AT,
        highest_sample_severity=highest,
        observations=alerts,
        **request.model_dump(),
    )


@router.post(
    "/assistant/chat",
    status_code=501,
    responses={501: {"model": AssistantResponse}},
)
def chat(_request: AssistantRequest) -> AssistantResponse:
    raise HTTPException(
        status_code=501,
        detail="The AI assistant is unavailable in Phase 1. Explore the sample conditions in Risk Analysis.",
    )

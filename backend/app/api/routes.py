from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Query, Request

from ..intelligence import ServiceErrorResponse
from ..risk_engine import calculate
from ..route_intelligence import AnalysisRequest, RiskInputs, RouteAnalysis, RouteInput, RouteOptions, SegmentRisk

router = APIRouter(tags=["Route risk intelligence"])
ROUTING_ERRORS = {404: {"description": "No routable path"}, 503: {"model": ServiceErrorResponse}}


@router.post("/routes/analyze", response_model=RouteAnalysis, responses=ROUTING_ERRORS)
async def analyze(payload: AnalysisRequest, request: Request):
    return await request.app.state.route_analysis.analyze(payload)


@router.get("/routes/alternatives", response_model=RouteOptions, responses=ROUTING_ERRORS)
async def alternatives(request: Request, route: Annotated[RouteInput, Query()]):
    return (await request.app.state.routing.get(route)).options


@router.post("/risk/calculate", response_model=SegmentRisk)
def calculate_risk(payload: RiskInputs):
    return calculate(payload, datetime.now(timezone.utc))

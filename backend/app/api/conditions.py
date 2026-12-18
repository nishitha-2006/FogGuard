from typing import Literal

from fastapi import APIRouter

from ..scenario import ALERTS, CORRIDOR, OBSERVED_AT, visibility_samples
from ..schemas import AnalyticsResponse, OverviewResponse, Weather

router = APIRouter(tags=["Conditions"])


@router.get("/overview", response_model=OverviewResponse)
def overview():
    return OverviewResponse(
        observed_at=OBSERVED_AT,
        corridor=CORRIDOR,
        weather=Weather(
            visibility_mi=0.8,
            temperature_f=24,
            wind_mph=18,
            wind_direction="NW",
            condition="Low visibility",
            road_surface="Possible ice",
        ),
        alerts=[alert for _, alert in ALERTS],
    )


@router.get("/analytics", response_model=AnalyticsResponse)
def analytics(hours: Literal["6", "12", "24"] = "12"):
    window = int(hours)
    return AnalyticsResponse(
        observed_at=OBSERVED_AT,
        hours=window,
        visibility=visibility_samples(window),
    )

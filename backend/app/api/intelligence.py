from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from ..intelligence import ForecastResponse, FogPrediction, FogRequest, ModelInfo, ServiceErrorResponse, StationCode

router = APIRouter(tags=["Weather intelligence"])
ERRORS = {503: {"model": ServiceErrorResponse}}


@router.get("/weather/forecast", response_model=ForecastResponse, responses=ERRORS)
async def forecast(request: Request, station: StationCode = StationCode.DEN):
    return await request.app.state.weather.get(station)


@router.get("/predict/model-info", response_model=ModelInfo, responses=ERRORS)
def model_info(request: Request):
    return request.app.state.prediction.info()


@router.post("/predict/fog", response_model=FogPrediction, responses=ERRORS)
async def fog_prediction(payload: FogRequest, request: Request):
    prediction = request.app.state.prediction
    await run_in_threadpool(prediction.info)
    response = await request.app.state.weather.get(payload.station)
    hour = next((row for row in response.hours if row.valid_at == payload.valid_at), None)
    if hour is None:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "forecast_hour_unavailable",
                "message": "Select an available upcoming forecast hour. Refresh the forecast to update the list.",
            },
        )
    return await run_in_threadpool(prediction.predict, response, hour)

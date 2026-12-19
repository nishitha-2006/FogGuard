import logging
from contextlib import asynccontextmanager

import httpx

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import cloud, conditions, intelligence, routes, travel
from .cloud.runtime import build_cloud, build_prediction, build_runtime
from .config import get_settings
from .schemas import HealthResponse
from .services.errors import ServiceUnavailable
VERSION = "0.4.0"


@asynccontextmanager
async def lifespan(application: FastAPI):
    settings = get_settings()
    async with httpx.AsyncClient(timeout=httpx.Timeout(8, connect=4)) as client:
        services = build_cloud(settings)
        runtime = build_runtime(settings, client, build_prediction(settings, services))
        application.state.cloud = services
        application.state.runtime = runtime
        application.state.bedrock_model_id = settings.bedrock_model_id
        for name in ("weather", "routing", "route_analysis", "prediction"):
            setattr(application.state, name, getattr(runtime, name))
        yield


app = FastAPI(title="FogGuard API", version=VERSION, lifespan=lifespan)
api = APIRouter(prefix="/api")


@api.get("/health", response_model=HealthResponse, tags=["System"])
def health():
    return HealthResponse(version=VERSION)


@app.exception_handler(ServiceUnavailable)
async def unavailable(_request: Request, exc: ServiceUnavailable):
    return JSONResponse({"detail": exc.issue.model_dump()}, status_code=503)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    logging.getLogger(__name__).error(
        "Unhandled request failure on %s", request.url.path, exc_info=exc
    )
    return JSONResponse({"detail": "An unexpected server error occurred."}, status_code=500)


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization", "X-FogGuard-Identity"],
)
api.include_router(conditions.router)
api.include_router(travel.router)
api.include_router(intelligence.router)
api.include_router(routes.router)
api.include_router(cloud.router)
app.include_router(api)

import logging

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import conditions, travel
from .config import get_settings
from .schemas import HealthResponse

VERSION = "0.1.0"
app = FastAPI(title="FogGuard API", version=VERSION)
api = APIRouter(prefix="/api")


@api.get("/health", response_model=HealthResponse, tags=["System"])
def health():
    return HealthResponse(version=VERSION)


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
    allow_headers=["Content-Type"],
)
api.include_router(conditions.router)
api.include_router(travel.router)
app.include_router(api)

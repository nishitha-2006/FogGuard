"""Browser-test ASGI entry point with isolated upstream HTTP fixtures.

FastAPI, request validation, route segmentation, the model and risk code are the
production code. Only upstream responses are controlled. Do not deploy this app.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx

from backend.app.cloud.runtime import Cloud, build_prediction, build_runtime
from backend.app.config import Settings
from backend.app.main import app
from backend.app.services.weather import FIELDS


def upstream(request: httpx.Request) -> httpx.Response:
    host = urlsplit(str(request.url)).hostname
    if host == "router.project-osrm.org":
        route = {
            "distance": 52000, "duration": 3600,
            "geometry": {"type": "LineString", "coordinates": [
                [-105.029, 39.761], [-105.244, 39.733], [-105.514, 39.741],
            ]},
            "legs": [{"annotation": {"distance": [26000, 26000], "duration": [1000, 2600]}}],
        }
        return httpx.Response(200, json={"code": "Ok", "routes": [route]})
    if host == "api.weather.gov":
        return httpx.Response(200, json={"features": []})
    if host == "api.open-meteo.com":
        coordinates = request.url.params["latitude"].split(",")
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        forecast = {
            "utc_offset_seconds": 0,
            "hourly_units": {"time": "unixtime", **{key: field[1] for key, field in FIELDS.items()}},
            "hourly": {
                "time": [int(now.timestamp()) + index * 3600 for index in range(48)],
                "temperature_2m": [0.9] * 48,
                "relative_humidity_2m": [97] * 48,
                "dew_point_2m": [0.6] * 48,
                "wind_speed_10m": [46] * 3 + [20] * 45,
                "precipitation": [3.0] * 3 + [0] * 45,
                "visibility": [450] * 3 + [14000] * 45,
            },
        }
        return httpx.Response(200, json=forecast if len(coordinates) == 1 else [forecast for _ in coordinates])
    return httpx.Response(503)


@asynccontextmanager
async def test_lifespan(application):
    settings = Settings(_env_file=None, aws_region=None, model_bucket=None,
                        bedrock_model_id=None, monitor_table=None, sns_topic_prefix=None)
    cloud = Cloud(None, None, None, None)
    async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
        runtime = build_runtime(settings, client, build_prediction(settings, cloud))
        application.state.cloud = cloud
        application.state.runtime = runtime
        application.state.bedrock_model_id = None
        for name in ("weather", "routing", "route_analysis", "prediction"):
            setattr(application.state, name, getattr(runtime, name))
        yield


app.router.lifespan_context = test_lifespan

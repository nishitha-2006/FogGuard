import asyncio
import logging
from datetime import datetime, timezone
from time import monotonic

import httpx
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from ..intelligence import ForecastHour, ForecastResponse, STATIONS, StationCode
from .errors import ServiceUnavailable

LOG = logging.getLogger(__name__)
FIELDS = {
    "temperature_2m": ("temperature_c", "°C", -100, 70),
    "relative_humidity_2m": ("relative_humidity_pct", "%", 0, 100),
    "dew_point_2m": ("dew_point_c", "°C", -100, 70),
    "wind_speed_10m": ("wind_speed_kmh", "km/h", 0, 300),
    "precipitation": ("precipitation_mm", "mm", 0, 350),
    "visibility": ("visibility_m", "m", 0, 1_000_000),
}


def forecast_parameters(latitude: float | str, longitude: float | str) -> dict:
    return {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(FIELDS),
        "forecast_hours": 48,
        "timezone": "GMT",
        "timeformat": "unixtime",
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }


class HourlyPayload(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)

    time: list[StrictInt] = Field(min_length=1, max_length=72)
    temperature_2m: list[float | None] | None = None
    relative_humidity_2m: list[float | None] | None = None
    dew_point_2m: list[float | None] | None = None
    wind_speed_10m: list[float | None] | None = None
    precipitation: list[float | None] | None = None
    visibility: list[float | None] | None = None

    @model_validator(mode="after")
    def validate_arrays(self):
        if self.time != sorted(set(self.time)) or any(t % 3600 for t in self.time):
            raise ValueError("Forecast times must be increasing, unique UTC hours.")
        for name in FIELDS:
            values = getattr(self, name)
            if values is not None and len(values) != len(self.time):
                raise ValueError(f"Forecast array length mismatch for {name}.")
        return self


class OpenMeteoPayload(BaseModel):
    utc_offset_seconds: StrictInt
    hourly_units: dict[str, str]
    hourly: HourlyPayload

    @model_validator(mode="after")
    def validate_units(self):
        if self.utc_offset_seconds != 0 or self.hourly_units.get("time") != "unixtime":
            raise ValueError("Expected UTC epoch forecast times.")
        for name, (_, unit, _, _) in FIELDS.items():
            if getattr(self.hourly, name) is not None and self.hourly_units.get(name) != unit:
                raise ValueError(f"Unexpected forecast unit for {name}.")
        return self

    def forecast_hours(self):
        rows = []
        for index, timestamp in enumerate(self.hourly.time):
            fields = {}
            for name, (label, _, low, high) in FIELDS.items():
                series = getattr(self.hourly, name)
                value = series[index] if series is not None else None
                fields[label] = value if value is not None and low <= value <= high else None
            rows.append(ForecastHour(valid_at=datetime.fromtimestamp(timestamp, timezone.utc), **fields))
        return rows


class ForecastService:
    def __init__(self, client: httpx.AsyncClient, url: str, ttl: int):
        self.client = client
        self.url = url
        self.ttl = ttl
        self.cache: dict[StationCode, tuple[float, ForecastResponse]] = {}
        self.locks = {station: asyncio.Lock() for station in STATIONS}

    async def get(self, code: StationCode) -> ForecastResponse:
        async with self.locks[code]:
            cached = self.cache.get(code)
            if cached and monotonic() < cached[0]:
                forecast = cached[1]
            else:
                forecast = await self.fetch(code)
                self.cache[code] = (monotonic() + self.ttl, forecast)

        now = datetime.now(timezone.utc)
        upcoming = [row for row in forecast.hours if row.valid_at >= now][:25]
        if not upcoming:
            raise ServiceUnavailable("forecast_unavailable", "Open-Meteo returned no upcoming forecast hours.")
        return forecast.model_copy(update={"hours": upcoming})

    async def fetch(self, code: StationCode) -> ForecastResponse:
        station = STATIONS[code]
        try:
            response = await self.client.get(
                self.url, params=forecast_parameters(station.latitude, station.longitude)
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            LOG.warning("Open-Meteo request failed for %s: %s", code, type(exc).__name__)
            raise ServiceUnavailable(
                "weather_unavailable", "Open-Meteo is unavailable. Try refreshing the forecast shortly."
            ) from exc
        try:
            payload = OpenMeteoPayload.model_validate(response.json())
            hours = payload.forecast_hours()
        except (ValueError, OverflowError, OSError) as exc:
            LOG.warning("Open-Meteo returned an invalid forecast for %s: %s", code, type(exc).__name__)
            raise ServiceUnavailable(
                "weather_invalid", "Open-Meteo returned an invalid forecast response. Please try again."
            ) from exc
        if not any(row.valid_at >= datetime.now(timezone.utc) for row in hours):
            raise ServiceUnavailable("forecast_unavailable", "Open-Meteo returned no upcoming forecast hours.")
        return ForecastResponse(station=station, retrieved_at=datetime.now(timezone.utc), hours=hours)

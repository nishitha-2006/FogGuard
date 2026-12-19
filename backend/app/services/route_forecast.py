import asyncio
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from time import monotonic

import httpx

from ..intelligence import ForecastHour
from ..schemas import Coordinate
from .weather import OpenMeteoPayload, forecast_parameters


@dataclass(frozen=True)
class ForecastSnapshot:
    retrieved_at: datetime
    hours: list[ForecastHour]


def weather_key(point: Coordinate) -> tuple[float, float]:
    return round(point.lat, 4), round(point.lng, 4)


class RouteForecastService:
    def __init__(self, client: httpx.AsyncClient, url: str, ttl: int):
        self.client = client
        self.url = url
        self.ttl = ttl
        self.lock = asyncio.Lock()
        self.cache: OrderedDict[tuple[float, float], tuple[float, ForecastSnapshot]] = OrderedDict()

    async def get(self, points: list[Coordinate]) -> dict[tuple[float, float], ForecastSnapshot]:
        keys = list(dict.fromkeys(weather_key(point) for point in points))
        async with self.lock:
            now = monotonic()
            result = {key: self.cache[key][1] for key in keys if key in self.cache and self.cache[key][0] > now}
            uncached = [key for key in keys if key not in result]
            batches = await asyncio.gather(*(self.fetch(uncached[index:index + 12]) for index in range(0, len(uncached), 12)))
            for batch in batches:
                result.update(batch)
                for key, snapshot in batch.items():
                    self.cache[key] = (monotonic() + self.ttl, snapshot)
                    self.cache.move_to_end(key)
            while len(self.cache) > 256:
                self.cache.popitem(last=False)
        return result

    async def fetch(self, keys: list[tuple[float, float]]) -> dict[tuple[float, float], ForecastSnapshot]:
        try:
            response = await self.client.get(self.url, params=forecast_parameters(
                ",".join(str(lat) for lat, _ in keys), ",".join(str(lng) for _, lng in keys)
            ))
            response.raise_for_status()
            payload = response.json()
            rows = payload if isinstance(payload, list) else [payload]
            if len(rows) != len(keys):
                return {}
        except (httpx.HTTPError, ValueError):
            return {}

        retrieved = datetime.now(timezone.utc)
        result = {}
        for key, row in zip(keys, rows):
            try:
                hours = OpenMeteoPayload.model_validate(row).forecast_hours()
            except (ValueError, OverflowError, OSError):
                continue
            if hours and hours[-1].valid_at >= retrieved:
                result[key] = ForecastSnapshot(retrieved, hours)
        return result

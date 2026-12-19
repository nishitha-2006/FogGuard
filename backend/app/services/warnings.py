import asyncio
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from time import monotonic

import httpx

from ..route_intelligence import OfficialWarning, WarningStatus
from ..schemas import Coordinate
from .route_forecast import weather_key


@dataclass(frozen=True)
class WarningSnapshot:
    status: WarningStatus
    retrieved_at: datetime | None
    alerts: list[OfficialWarning]


def unavailable() -> WarningSnapshot:
    return WarningSnapshot("unavailable", None, [])


class WarningService:
    def __init__(self, client: httpx.AsyncClient, url: str, user_agent: str):
        self.client = client
        self.url = url
        self.user_agent = user_agent
        self.limit = asyncio.Semaphore(4)
        self.cache: OrderedDict[tuple[float, float], tuple[float, WarningSnapshot]] = OrderedDict()
        self.inflight: dict[tuple[float, float], asyncio.Task] = {}

    async def get(self, points: list[Coordinate]) -> dict[tuple[float, float], WarningSnapshot]:
        keys = list(dict.fromkeys(weather_key(point) for point in points))
        if not keys:
            return {}
        tasks = {key: asyncio.create_task(self.get_point(key)) for key in keys}
        done, pending = await asyncio.wait(tasks.values(), timeout=8)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        return {key: task.result() if task in done else unavailable() for key, task in tasks.items()}

    async def get_point(self, key: tuple[float, float]) -> WarningSnapshot:
        cached = self.cache.get(key)
        if cached is not None and monotonic() < cached[0]:
            self.cache.move_to_end(key)
            return cached[1]
        if key not in self.inflight:
            self.inflight[key] = asyncio.create_task(self.fetch_and_store(key))
        return await asyncio.shield(self.inflight[key])

    async def fetch_and_store(self, key: tuple[float, float]) -> WarningSnapshot:
        try:
            async with self.limit:
                result = await self.fetch(key)
            if result.status != "unavailable":
                self.cache[key] = (monotonic() + 300, result)
                self.cache.move_to_end(key)
                if len(self.cache) > 256:
                    self.cache.popitem(last=False)
            return result
        finally:
            self.inflight.pop(key, None)

    async def fetch(self, key: tuple[float, float]) -> WarningSnapshot:
        try:
            response = await self.client.get(self.url, params={"point": f"{key[0]},{key[1]}"}, headers={
                "User-Agent": self.user_agent, "Accept": "application/geo+json",
            })
            if response.status_code in {400, 404}:
                detail = response.json()
                message = str(detail.get("detail", "")).lower()
                if "out of bounds" in message or "outside" in message:
                    return WarningSnapshot("outside_coverage", None, [])
            response.raise_for_status()
            payload = response.json()
            features = payload["features"]
            if not isinstance(features, list) or len(features) > 100 or payload.get("pagination"):
                return unavailable()
            alerts = []
            for feature in features:
                row = feature["properties"]
                alerts.append(OfficialWarning(
                    event=row["event"], severity=row.get("severity") or "Unknown",
                    headline=row.get("headline") or row["event"],
                    starts_at=row.get("onset") or row["effective"],
                    ends_at=row.get("ends") or row["expires"],
                ))
            return WarningSnapshot("available", datetime.now(timezone.utc), alerts)
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            return unavailable()

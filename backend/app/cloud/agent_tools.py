import asyncio
import logging
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from ..intelligence import FogRequest, STATIONS, StationCode
from ..route_intelligence import AnalysisRequest, RouteInput
from ..services.errors import ServiceUnavailable
from ..services.route_forecast import weather_key
from ..services.routing import resolve
from .contracts import ToolEvidence
from .storage import ALERT, JOURNEY, journey_view, notification_view

LOG = logging.getLogger(__name__)


def risk_score(score, quality):
    if score is None:
        return "unrated because a required input is unavailable"
    return ("at least " if quality == "partial" else "") + f"{score}/100"


class AgentTools:
    def __init__(self, runtime, store, owner: str):
        self.runtime = runtime
        self.store = store
        self.owner = owner
        self.evidence: list[ToolEvidence] = []
        self.attempts = 0
        self.analyses = {}

    async def collect(self, name: str, title: str, source: str, operation, *args) -> dict:
        self.attempts += 1
        if self.attempts > 7:
            return {"status": "unavailable", "message": "The tool budget for this reply was reached."}
        identifier = f"e{self.attempts}"
        try:
            message, as_of, details, status = await operation(*args)
        except ServiceUnavailable as exc:
            message, as_of, details, status = exc.issue.message, None, {}, "unavailable"
        except (HTTPException, ValidationError, ValueError):
            message = "Provide a supported airport or route location and a valid forecast time for this tool."
            as_of, details, status = None, {}, "unavailable"
        except Exception as exc:
            LOG.warning("agent_tool_unavailable tool=%s error=%s", name, type(exc).__name__)
            message, as_of, details, status = "The evidence source is temporarily unavailable.", None, {}, "unavailable"
        evidence = ToolEvidence(
            id=identifier, tool=name, title=title, source=source, status=status,
            message=message, as_of=as_of, details=details,
        )
        self.evidence.append(evidence)
        return evidence.model_dump(mode="json")

    async def weather(self, station: str):
        forecast = await self.runtime.weather.get(StationCode(station.upper().removeprefix("K")))
        hour = forecast.hours[0]
        fields = [
            ("temperature", hour.temperature_c, "°C"), ("humidity", hour.relative_humidity_pct, "%"),
            ("visibility", hour.visibility_m, "m"), ("wind", hour.wind_speed_kmh, "km/h"),
            ("preceding-hour precipitation", hour.precipitation_mm, "mm"),
        ]
        values = ", ".join(f"{label} {value:g} {unit}" for label, value, unit in fields if value is not None)
        missing = any(value is None for _, value, _ in fields)
        status = "unavailable" if not values else "partial" if missing else "ok"
        message = f"{forecast.station.name} · {hour.valid_at:%Y-%m-%d %H:%M UTC} forecast: {values}." if values else "The forecast row has no usable measurements."
        return message, forecast.retrieved_at, {
            "station": forecast.station.name, "forecast": hour.model_dump(mode="json"),
        }, status

    async def routes(self, origin: str, destination: str):
        result = await self.runtime.routing.get(RouteInput(origin=origin, destination=destination))
        data = result.options
        primary = data.routes[0]
        message = (
            f"OSRM found {len(data.routes)} route option(s) from {data.origin.name} to {data.destination.name}. "
            f"The primary route is {primary.distance_km:.1f} km with an estimated {primary.duration_minutes:.0f}-minute drive."
        )
        return message, data.retrieved_at, {
            "origin": data.origin.name, "destination": data.destination.name,
            "routes": [row.model_dump(exclude={"geometry"}) for row in data.routes],
        }, "ok"

    async def fog(self, station: str, valid_at: str | None):
        code = StationCode(station.upper().removeprefix("K"))
        forecast = await self.runtime.weather.get(code)
        selected = FogRequest(station=code, valid_at=valid_at).valid_at if valid_at else forecast.hours[0].valid_at
        hour = next((row for row in forecast.hours if row.valid_at == selected), None)
        if hour is None:
            raise ServiceUnavailable("forecast_hour_unavailable", "Choose an available hourly forecast time.")
        prediction = await run_in_threadpool(self.runtime.prediction.predict, forecast, hour)
        probability = prediction.fog_probability
        display = "<0.01%" if 0 < probability < 0.0001 else f"{probability:.2%}"
        message = (
            f"The experimental fog model estimated {display} probability of fog-limited visibility for "
            f"{forecast.station.name} at {hour.valid_at:%Y-%m-%d %H:%M UTC}. "
            "The classifier was evaluated on airport observations and had low held-out recall."
        )
        return message, forecast.retrieved_at, {
            "model_version": prediction.model_version, "forecast_at": hour.valid_at.isoformat(),
            "fog_probability": probability, "visibility_category": prediction.visibility_category,
            "risk_category": prediction.risk_category,
        }, "ok"

    async def analysis(self, origin: str, destination: str, offsets: list[int], departure_at: str | None, comparison: bool):
        request = AnalysisRequest(origin=origin, destination=destination, departure_at=departure_at, offsets_hours=offsets)
        key = (request.origin.casefold(), request.destination.casefold(), request.departure_at, tuple(request.offsets_hours))
        if key not in self.analyses:
            self.analyses[key] = asyncio.create_task(self.runtime.route_analysis.analyze(request))
        result = await self.analyses[key]
        route = result.routes[0]
        first = route.departures[0]
        message = (
            f"{result.origin.name} to {result.destination.name} · "
            f"{first.departure_at:%Y-%m-%d %H:%M UTC}: {risk_score(first.score, first.data_quality)}. "
            f"{first.explanation}"
        )
        if comparison:
            message = " ".join(
                f"{departure.departure_at:%Y-%m-%d %H:%M UTC}: "
                f"{risk_score(departure.score, departure.data_quality)} · {departure.explanation}"
                for departure in route.departures
            )
        peak = next((segment for segment in first.segments if segment.segment_id == first.highest_risk_segment), None)
        rows = [departure.model_dump(mode="json", exclude={"segments"}) for departure in route.departures]
        details = {
            "origin": result.origin.name, "destination": result.destination.name,
            "departure_windows": rows, "distance_km": route.distance_km, "duration_minutes": route.duration_minutes,
            "peak_factors": [factor.model_dump() for factor in peak.risk.factors if factor.points > 0] if peak else [],
            "sources": ["OSRM", "Open-Meteo", "FogGuard fog model", "NWS"],
        }
        status = "ok" if all(row.data_quality == "complete" for row in route.departures) else "partial"
        return message, result.evaluated_at, details, status

    async def advisories(self, location: str):
        from ..schemas import Coordinate

        airport = location.strip().upper().removeprefix("K")
        if airport in STATIONS:
            station = STATIONS[airport]
            point = Coordinate(lat=station.latitude, lng=station.longitude)
            name = station.name
        else:
            place = resolve(location)
            point, name = place.coordinate, place.name
        selected = (await self.runtime.warnings.get([point]))[weather_key(point)]
        if selected.status != "available":
            return f"Official NWS warning coverage is {selected.status.replace('_', ' ')} for {name}.", None, {}, "unavailable"
        count = len(selected.alerts)
        message = (
            f"The current NWS feed returned {count} active alert(s) for {name}. "
            + ("; ".join(item.event for item in selected.alerts[:4]) + "." if count else "Future advisories may still be issued.")
        )
        return message, selected.retrieved_at, {
            "location": name, "alerts": [item.model_dump(mode="json") for item in selected.alerts[:15]],
        }, "ok"

    async def alerts(self, action: str, origin: str | None, destination: str | None):
        if action == "prepare" and origin and destination:
            first, last = resolve(origin), resolve(destination)
            return (
                f"Review a monitoring subscription for {first.name} to {last.name} using the monitoring form.",
                None, {"draft": {"origin": first.name, "destination": last.name}}, "ok",
            )
        if self.store is None:
            raise ServiceUnavailable("monitoring_unavailable", "Route monitoring storage is unavailable.")
        rows, alerts = await asyncio.gather(
            run_in_threadpool(self.store.list_records, self.owner, JOURNEY, 8),
            run_in_threadpool(self.store.list_records, self.owner, ALERT, 8),
        )
        return f"Monitoring returned {len(rows)} saved journeys and {len(alerts)} recent alerts.", datetime.now(timezone.utc), {
            "journeys": [journey_view(row).model_dump(mode="json") for row in rows],
            "notifications": [notification_view(row).model_dump(mode="json") for row in alerts],
        }, "ok"

    def strands_tools(self):
        from strands import tool

        @tool
        async def get_weather(station: str):
            """Fetch the next hourly Open-Meteo forecast at DEN, BJC, APA, EGE, or ASE."""
            return await self.collect("get_weather", "Hourly weather", "Open-Meteo", self.weather, station)

        @tool
        async def get_routes(origin: str, destination: str):
            """Fetch actual driving routes between listed Colorado stops or literal latitude, longitude pairs."""
            return await self.collect("get_routes", "OSRM route options", "OSRM / OpenStreetMap", self.routes, origin, destination)

        @tool
        async def predict_fog(station: str, valid_at: str | None = None):
            """Run the trained fog model for a supported airport, optionally at an ISO 8601 forecast hour with an offset."""
            return await self.collect("predict_fog", "Fog model prediction", "FogGuard model / Open-Meteo", self.fog, station, valid_at)

        @tool
        async def calculate_route_risk(origin: str, destination: str, departure_at: str | None = None):
            """Analyze the primary route with the deterministic risk engine. Departure is now or an ISO time with offset."""
            return await self.collect(
                "calculate_route_risk", "Route risk assessment", "FogGuard risk engine",
                self.analysis, origin, destination, [0], departure_at, False,
            )

        @tool
        async def compare_departures(origin: str, destination: str, departure_at: str | None = None, offsets_hours: list[int] | None = None):
            """Compare real forecast risk across departure windows using unique hour offsets in [0, 24]. Defaults to 0, 3, 6."""
            return await self.collect(
                "compare_departures", "Departure comparison", "FogGuard risk engine",
                self.analysis, origin, destination, offsets_hours or [0, 3, 6], departure_at, True,
            )

        @tool
        async def get_official_advisories(location: str):
            """Read current NWS alerts at a listed stop, an airport code, or a literal latitude, longitude pair."""
            return await self.collect("get_official_advisories", "Official advisories", "National Weather Service", self.advisories, location)

        @tool
        async def manage_alerts(action: Literal["list", "prepare"], origin: str | None = None, destination: str | None = None):
            """List the user's journeys and notifications or prepare an origin/destination for user-confirmed monitoring."""
            return await self.collect("manage_alerts", "Alert management", "FogGuard monitoring / DynamoDB", self.alerts, action, origin, destination)

        return [get_weather, get_routes, predict_fog, calculate_route_risk, compare_departures, get_official_advisories, manage_alerts]

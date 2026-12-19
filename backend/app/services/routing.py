import asyncio
from collections import OrderedDict
from dataclasses import dataclass
from math import isfinite
from datetime import datetime, timezone
from time import monotonic

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError

from ..route_intelligence import PlacePoint, RouteGeometry, RouteInput, RouteOptions
from ..scenario import STOPS
from ..schemas import Coordinate
from .errors import ServiceUnavailable

PLACES = {
    place.value.casefold(): (place.value, lat, lng)
    for place, (_, lat, lng) in STOPS.items()
}
PLACES.update({
    "boulder": ("Boulder", 40.0150, -105.2705),
    "golden": ("Golden", 39.7555, -105.2211),
    "fort collins": ("Fort Collins", 40.5853, -105.0844),
    "colorado springs": ("Colorado Springs", 38.8339, -104.8214),
    "breckenridge": ("Breckenridge", 39.4817, -106.0384),
})
COORDINATE_HINT = "Choose a listed Colorado stop or enter latitude, longitude."


def resolve(value: str) -> PlacePoint:
    known = PLACES.get(value.casefold())
    if known:
        name, lat, lng = known
    else:
        try:
            lat, lng = map(float, value.split(","))
            name = f"{lat:.5f}, {lng:.5f}"
        except ValueError as exc:
            raise HTTPException(422, detail={"code": "unknown_location", "message": COORDINATE_HINT}) from exc
    try:
        return PlacePoint(name=name, coordinate=Coordinate(lat=lat, lng=lng))
    except ValidationError as exc:
        raise HTTPException(422, detail={
            "code": "invalid_coordinates", "message": "Use a latitude from −90 to 90 and longitude from −180 to 180.",
        }) from exc


class Annotation(BaseModel):
    distance: list[float]
    duration: list[float]


class Leg(BaseModel):
    annotation: Annotation | None = None


class LineString(BaseModel):
    coordinates: list[tuple[float, float]] = Field(min_length=2)


class OSRMRoute(BaseModel):
    distance: float = Field(gt=0, allow_inf_nan=False)
    duration: float = Field(gt=0, allow_inf_nan=False)
    geometry: LineString
    legs: list[Leg]


@dataclass(frozen=True)
class RouteTrack:
    route: RouteGeometry
    distances: list[float]
    durations: list[float]


@dataclass(frozen=True)
class RoutingResult:
    options: RouteOptions
    tracks: list[RouteTrack]


def route_track(raw: OSRMRoute, index: int) -> RouteTrack:
    points = [Coordinate(lat=lat, lng=lng) for lng, lat in raw.geometry.coordinates]
    distances = [value for leg in raw.legs if leg.annotation for value in leg.annotation.distance]
    durations = [value for leg in raw.legs if leg.annotation for value in leg.annotation.duration]
    aligned = (
        len(distances) == len(durations) == len(points) - 1
        and all(isfinite(value) and value >= 0 for value in (*distances, *durations))
        and sum(distances) > 0 and sum(durations) > 0
    )
    if not aligned:
        from .segments import geodesic_m

        distances = [geodesic_m(start, end) for start, end in zip(points, points[1:])]
        durations = distances
        if sum(distances) <= 0:
            raise ValueError("OSRM geometry has no geographic length.")
    route = RouteGeometry(
        id=f"route-{index + 1}", distance_km=raw.distance / 1000, duration_minutes=raw.duration / 60,
        geometry=points, timing="osrm_annotations" if aligned else "distance_proportional",
    )
    return RouteTrack(route, distances, durations)


class RoutingService:
    def __init__(self, client: httpx.AsyncClient, url: str):
        self.client = client
        self.url = url.rstrip("/")
        self.lock = asyncio.Lock()
        self.next_request = 0.0
        self.cache: OrderedDict[str, tuple[float, datetime, list[RouteTrack]]] = OrderedDict()

    async def get(self, query: RouteInput) -> RoutingResult:
        origin = resolve(query.origin)
        destination = resolve(query.destination)
        coordinates = [origin.coordinate, destination.coordinate]
        key = ";".join(f"{point.lng:.6f},{point.lat:.6f}" for point in coordinates)
        if key.split(";")[0] == key.split(";")[1]:
            raise HTTPException(422, detail={"code": "same_location", "message": "Choose two different route endpoints."})
        async with self.lock:
            cached = self.cache.get(key)
            if cached is not None and monotonic() < cached[0]:
                self.cache.move_to_end(key)
                _, retrieved_at, tracks = cached
            else:
                await asyncio.sleep(max(0, self.next_request - monotonic()))
                self.next_request = monotonic() + 1
                tracks = await self.fetch(key)
                retrieved_at = datetime.now(timezone.utc)
                self.cache[key] = (monotonic() + 300, retrieved_at, tracks)
                self.cache.move_to_end(key)
                if len(self.cache) > 32:
                    self.cache.popitem(last=False)
        return RoutingResult(
            RouteOptions(retrieved_at=retrieved_at, origin=origin, destination=destination,
                         routes=[track.route for track in tracks]),
            tracks,
        )

    async def fetch(self, coordinates: str) -> list[RouteTrack]:
        try:
            response = await self.client.get(f"{self.url}/{coordinates}", params={
                "geometries": "geojson", "overview": "full", "alternatives": 2,
                "annotations": "distance,duration", "radiuses": "2000;2000",
            }, headers={"User-Agent": "FogGuard/0.3 route analysis"})
            if response.status_code not in {200, 400}:
                response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("Expected an OSRM response object.")
            code = payload.get("code")
            if code in {"NoRoute", "NoSegment"}:
                raise HTTPException(404, detail={
                    "code": "no_route", "message": "OSRM could not connect these points. Choose points closer to public roads.",
                })
            if code != "Ok" or not isinstance(payload.get("routes"), list) or not payload["routes"]:
                raise ValueError("No valid OSRM routes returned.")
            return [route_track(OSRMRoute.model_validate(row), index) for index, row in enumerate(payload["routes"][:3])]
        except (httpx.HTTPError, ValueError) as exc:
            raise ServiceUnavailable("routing_unavailable", "OSRM is unavailable or returned an invalid route. Please try again.") from exc

from bisect import bisect_left, bisect_right
from itertools import accumulate
from math import asin, ceil, cos, radians, sin, sqrt
from typing import TYPE_CHECKING

from ..route_intelligence import RouteSegment
from ..schemas import Coordinate

if TYPE_CHECKING:
    from .routing import RouteTrack


def longitude_delta(start: float, end: float) -> float:
    return (end - start + 180) % 360 - 180


def geodesic_m(start: Coordinate, end: Coordinate) -> float:
    latitude = radians(end.lat - start.lat)
    longitude = radians(longitude_delta(start.lng, end.lng))
    haversine = sin(latitude / 2) ** 2 + cos(radians(start.lat)) * cos(radians(end.lat)) * sin(longitude / 2) ** 2
    return 12_742_000 * asin(sqrt(min(1.0, haversine)))


def interpolate(start: Coordinate, end: Coordinate, fraction: float) -> Coordinate:
    longitude = start.lng + fraction * longitude_delta(start.lng, end.lng)
    return Coordinate(lat=start.lat + (end.lat - start.lat) * fraction, lng=(longitude + 180) % 360 - 180)


def divide_route(track: "RouteTrack") -> list[RouteSegment]:
    route = track.route
    distances = list(accumulate(track.distances, initial=0.0))
    durations = list(accumulate(track.durations, initial=0.0))
    total = distances[-1]
    count = min(12, ceil(route.distance_km / 20))

    def sample(distance):
        if distance == 0:
            return route.geometry[0], 0.0
        if distance >= total:
            return route.geometry[-1], route.duration_minutes
        index = bisect_right(distances, distance) - 1
        span = distances[index + 1] - distances[index]
        fraction = (distance - distances[index]) / span
        elapsed = durations[index] + fraction * (durations[index + 1] - durations[index])
        return interpolate(route.geometry[index], route.geometry[index + 1], fraction), elapsed / durations[-1] * route.duration_minutes

    segments = []
    for index in range(count):
        lower = total * index / count
        upper = total * (index + 1) / count
        midpoint, elapsed = sample((lower + upper) / 2)
        start, _ = sample(lower)
        end, _ = sample(upper)
        vertices = route.geometry[bisect_right(distances, lower):bisect_left(distances, upper)]
        segments.append(RouteSegment(
            id=index + 1,
            start_km=route.distance_km * index / count,
            end_km=route.distance_km * (index + 1) / count,
            expected_offset_minutes=elapsed,
            representative=midpoint,
            geometry=[start, *vertices, end],
        ))
    return segments

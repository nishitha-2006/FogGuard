"""Hand-authored fixtures for the Phase 1 Colorado corridor walkthrough."""

from datetime import datetime, timedelta, timezone

from .schemas import ConditionAlert, Coordinate, Place, Severity

OBSERVED_AT = datetime(2026, 1, 15, 17, tzinfo=timezone.utc)
CORRIDOR = "I-70 · Colorado Rockies"
STOPS = {
    Place.DENVER: (0, 39.761, -105.029),
    Place.IDAHO_SPRINGS: (32, 39.741, -105.514),
    Place.GEORGETOWN: (44, 39.708, -105.697),
    Place.SILVERTHORNE: (69, 39.632, -106.074),
    Place.VAIL: (98, 39.643, -106.378),
}
PLACES = list(STOPS)
ROUTE_NODES = [
    (0, 39.761, -105.029), (8, 39.779, -105.146), (15, 39.710, -105.213),
    (24, 39.728, -105.400), (32, 39.741, -105.514), (38, 39.763, -105.615),
    (44, 39.708, -105.697), (50, 39.694, -105.844), (56, 39.680, -105.918),
    (63, 39.647, -106.006), (69, 39.632, -106.074), (75, 39.599, -106.113),
    (84, 39.529, -106.221), (90, 39.587, -106.281), (98, 39.643, -106.378),
]
ALERTS = [
    (52, ConditionAlert(
        id="fog", title="Dense fog", location="Georgetown · I-70",
        detail="Sample visibility dips below 0.5 mi west of Georgetown.",
        severity=Severity.HIGH, position=Coordinate(lat=39.689, lng=-105.832),
    )),
    (86, ConditionAlert(
        id="ice", title="Possible black ice", location="Vail Pass · I-70",
        detail="The sample includes freezing pavement on the pass.",
        severity=Severity.MODERATE, position=Coordinate(lat=39.538, lng=-106.242),
    )),
    (65, ConditionAlert(
        id="wind", title="Gusty crosswinds", location="Silverthorne · I-70",
        detail="Crosswinds appear in the sample near the tunnel approach.",
        severity=Severity.LOW, position=Coordinate(lat=39.643, lng=-106.024),
    )),
]
VISIBILITY = [
    4.7, 4.5, 4.9, 4.4, 4.1, 3.7, 3.2, 3.6, 3.2, 3.0, 2.8, 2.5,
    2.7, 2.1, 1.6, 1.9, 1.2, 0.6, 0.9, 0.5, 0.4, 0.7, 0.6, 0.8,
]


def route_section(origin: Place, destination: Place):
    start = STOPS[origin][0]
    end = STOPS[destination][0]
    lower, upper = sorted((start, end))
    points = [
        Coordinate(lat=lat, lng=lng)
        for mile, lat, lng in ROUTE_NODES
        if lower <= mile <= upper
    ]
    if start > end:
        points.reverse()
    alerts = [alert for mile, alert in ALERTS if lower <= mile <= upper]
    return upper - lower, points, alerts


def visibility_samples(hours: int):
    return [
        {
            "observed_at": OBSERVED_AT - timedelta(hours=hours - index - 1),
            "visibility_mi": value,
        }
        for index, value in enumerate(VISIBILITY[-hours:])
    ]

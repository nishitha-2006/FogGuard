"""Point-weather features shared by the historical and live pipelines."""

import numpy as np
import pandas as pd

INPUTS = (
    "temperature_c",
    "relative_humidity_pct",
    "dew_point_c",
    "wind_speed_kmh",
    "precipitation_mm",
)
FEATURES = INPUTS + ("dew_point_spread_c", "hour_sin", "hour_cos")
FEATURE_LABELS = {
    "temperature_c": "Temperature",
    "relative_humidity_pct": "Relative humidity",
    "dew_point_c": "Dew point",
    "wind_speed_kmh": "Wind speed",
    "precipitation_mm": "Preceding-hour precipitation",
    "dew_point_spread_c": "Temperature–dew point spread",
    "hour_sin": "Hour of day (sine)",
    "hour_cos": "Hour of day (cosine)",
}
FEATURE_UNITS = dict(zip(FEATURES, ("°C", "%", "°C", "km/h", "mm", "°C", "", "")))
BOUNDS = {
    "temperature_c": (-100, 70),
    "relative_humidity_pct": (0, 100),
    "dew_point_c": (-100, 70),
    "wind_speed_kmh": (0, 300),
    "precipitation_mm": (0, 350),
}


def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    timestamp = pd.to_datetime(frame["valid_time"], utc=True, errors="coerce")
    weather = frame.loc[:, list(INPUTS)].astype(float).copy()
    for name, (low, high) in BOUNDS.items():
        weather[name] = weather[name].where(weather[name].between(low, high))
    spread = weather["temperature_c"] - weather["dew_point_c"]
    inconsistent_dew = spread < -1
    weather.loc[inconsistent_dew, "dew_point_c"] = np.nan
    weather["dew_point_spread_c"] = spread.where(~inconsistent_dew).clip(lower=0)
    hour = timestamp.dt.hour
    angle = 2 * np.pi * hour / 24
    weather["hour_sin"] = np.sin(angle)
    weather["hour_cos"] = np.cos(angle)
    return weather.loc[:, list(FEATURES)]

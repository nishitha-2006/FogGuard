import pandas as pd
from pandas.testing import assert_frame_equal

from dataset.prepare import clean_observations
from ml.features import FEATURES, INPUTS, build_features
from ml.workflow import WINDOWS, load_splits


def test_cleaning_deduplicates_by_input_quality_and_never_fills_labels():
    routine = {
        "station": "DEN", "valid": "2025-01-02 00:53", "tmpf": "32", "dwpf": "31",
        "relh": "98", "sknt": "2", "p01i": "T", "vsby": "0.5", "wxcodes": "FZFG",
        "metar": "KDEN 020053Z 2KT 1/2SM FZFG",
    }
    raw = pd.DataFrame([
        routine,
        {**routine, "valid": "2025-01-02 00:55", "sknt": "M", "vsby": "10", "wxcodes": "M"},
        {**routine, "valid": "2025-01-02 01:53", "wxcodes": "-SN"},
        {**routine, "valid": "2025-01-02 02:53", "vsby": "M"},
        {**routine, "valid": "2025-01-02 03:53", "sknt": "M"},
    ])
    cleaned = clean_observations(raw)
    assert cleaned["fog_label"].tolist() == [1, 0, 1]
    assert cleaned["precipitation_mm"].tolist() == [0, 0, 0]
    assert pd.isna(cleaned.iloc[-1]["wind_speed_kmh"])


def test_feature_contract_is_identical_for_station_and_forecast_hour():
    weather = dict(zip(INPUTS, [2, 96, 1, 4, 0]))
    observation = {**weather, "valid_time": "2025-01-02T00:53:00Z", "station": "DEN",
                   "visibility_m": 400, "fog_label": 1}
    forecast = {**weather, "valid_time": "2025-01-02T00:00:00Z", "visibility_m": 30_000}
    offline = build_features(pd.DataFrame([observation]))
    live = build_features(pd.DataFrame([forecast]))
    assert tuple(offline.columns) == FEATURES
    assert_frame_equal(offline, live)


def test_splits_are_global_disjoint_utc_periods(tmp_path):
    rows = []
    for start, _ in WINDOWS.values():
        for label in (0, 1):
            rows.append({
                "valid_time": start + f"T0{label}:00:00Z",
                "fog_label": label,
                **dict(zip(INPUTS, [2, 96, 1, 4, 0])),
            })
    path = tmp_path / "reports.csv"
    pd.DataFrame(rows[::-1]).to_csv(path, index=False)
    splits = load_splits(path)
    last = None
    for _, labels, observations in splits.values():
        assert set(labels) == {0, 1}
        if last is not None:
            assert last < observations["valid_time"].min()
        last = observations["valid_time"].max()

"""Fetch routine Colorado ASOS/METAR reports and prepare a reproducible table.

Run from the repository root with python -m dataset.prepare.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ml.features import INPUTS, build_features
from .source import COLUMNS, END, ROOT, START, digest, download

FOG_WEATHER = r"(?:^|\s)[+-]?(?:FG|FZFG|BCFG|PRFG|MIFG)(?:\s|$)"


def clean_observations(raw):
    frame = raw.copy()
    frame["valid_time"] = pd.to_datetime(frame["valid"], utc=True, errors="coerce")
    frame["visibility_m"] = pd.to_numeric(frame["vsby"], errors="coerce") * 1609.344
    mask = (
        frame["valid_time"].ge(f"{START}-01-01")
        & frame["valid_time"].lt(f"{END}-01-01")
        & frame["visibility_m"].between(0, 160_000)
        & frame["metar"].str.startswith("K")
        & ~frame["metar"].str.contains(r"\bNIL\b", regex=True)
    )
    frame = frame.loc[mask].copy()
    for column in ("tmpf", "dwpf", "relh", "sknt", "p01i"):
        trace_handled = frame[column].replace("T", "0") if column == "p01i" else frame[column]
        frame[column] = pd.to_numeric(trace_handled, errors="coerce")
    frame["temperature_c"] = (frame["tmpf"] - 32) / 1.8
    frame["dew_point_c"] = (frame["dwpf"] - 32) / 1.8
    frame["relative_humidity_pct"] = frame["relh"]
    frame["wind_speed_kmh"] = frame["sknt"] * 1.852
    frame["precipitation_mm"] = frame["p01i"] * 25.4
    engineered = build_features(frame)
    frame[list(INPUTS)] = engineered[list(INPUTS)]
    frame["complete_inputs"] = frame[list(INPUTS)].notna().sum(axis=1)
    frame["hour"] = frame["valid_time"].dt.floor("h")
    frame = (
        frame.loc[frame["complete_inputs"] >= 3]
        .sort_values(["station", "hour", "complete_inputs", "valid_time", "metar"])
        .drop_duplicates(["station", "hour"], keep="last")
    )
    fog = frame["wxcodes"].str.contains(FOG_WEATHER, regex=True)
    frame["fog_label"] = (fog & frame["visibility_m"].le(1000)).astype(int)
    return frame[["station", "valid_time", *INPUTS, "visibility_m", "fog_label"]].sort_values(
        ["valid_time", "station"]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "raw")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "processed")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for raw_path, metadata in download(args.raw_dir, args.refresh):
        observations = pd.read_csv(raw_path, keep_default_na=False)
        station = metadata["station"]
        if observations.empty or list(observations.columns) != COLUMNS or set(observations["station"]) != {station}:
            raise ValueError(f"{station}: empty or unexpected station archive")
        print(f"{station}: {len(observations):,} raw reports", flush=True)
        results.append((observations, {**metadata, "reports": len(observations)}))
    frame = clean_observations(pd.concat([raw for raw, _ in results], ignore_index=True))
    if frame.empty or frame["fog_label"].nunique() != 2:
        raise ValueError("The prepared archive must contain both classes.")
    path = args.output_dir / "fog_observations.csv.gz"
    frame.to_csv(path, index=False, compression={"method": "gzip", "mtime": 0})
    manifest = {
        "source": "Iowa Environmental Mesonet ASOS/AWOS/METAR archive",
        "prepared_at": datetime.now(timezone.utc).isoformat(),
        "raw_sources": [source for _, source in results],
        "prepared_sha256": digest(path),
        "prepared_rows": len(frame),
        "fog_events": int(frame["fog_label"].sum()),
        "missing_inputs": {name: int(frame[name].isna().sum()) for name in INPUTS},
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {len(frame):,} station-hours with {manifest['fog_events']:,} fog events at {path}")


if __name__ == "__main__":
    main()

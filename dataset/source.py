"""Download the raw IEM archives without scientific dependencies."""

import argparse
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
ARCHIVE = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
STATIONS = ("DEN", "BJC", "APA", "EGE", "ASE")
START = 2020
END = 2026
FIELDS = ("tmpf", "dwpf", "relh", "sknt", "p01i", "vsby", "wxcodes", "metar")
COLUMNS = ["station", "valid", *FIELDS]


def source_url(station):
    return ARCHIVE + "?" + urlencode({
        "station": station, "data": FIELDS, "year1": START, "month1": 1, "day1": 1,
        "year2": END, "month2": 1, "day2": 1, "tz": "Etc/UTC", "format": "onlycomma",
        "latlon": "no", "elev": "no", "missing": "M", "trace": "T", "report_type": 3,
    }, doseq=True)


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def fetch_station(station, raw_dir, refresh):
    path = raw_dir / f"{station}-{START}-{END - 1}.csv"
    url = source_url(station)
    if refresh or not path.exists():
        request = Request(url, headers={"User-Agent": "FogGuard research dataset/0.2"})
        for attempt in range(3):
            try:
                with urlopen(request, timeout=75) as response:
                    raw = response.read()
                break
            except (URLError, TimeoutError):
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        header = raw.splitlines()[0].decode("ascii").split(",") if raw else []
        if header != COLUMNS:
            raise ValueError(f"{station}: unexpected archive columns {header}")
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(raw)
        temporary.replace(path)
    return path, {"station": station, "url": url, "file": path.name, "sha256": digest(path)}


def download(raw_dir, refresh=False):
    raw_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(lambda station: fetch_station(station, raw_dir, refresh), STATIONS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "raw")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    for path, source in download(args.raw_dir, args.refresh):
        print(f"{source['station']}: {path.stat().st_size:,} bytes", flush=True)

"""Probe the real upstream paths through a running FogGuard API."""

import argparse

import httpx


def run(base):
    failures = []

    def request(client, label, path, *, data=None):
        try:
            response = client.get(path) if data is None else client.post(path, json=data)
            payload = response.json()
            if not response.is_success:
                detail = payload.get("detail")
                code = detail.get("code") if isinstance(detail, dict) else None
                failures.append(label)
                print(f"{label}: unavailable (HTTP {response.status_code}, {code or 'request failed'})")
                return None
            return payload
        except (ValueError, httpx.RequestError):
            failures.append(label)
            print(f"{label}: unavailable (API connection or response failure)")
            return None

    with httpx.Client(base_url=base.rstrip("/") + "/api/", timeout=45) as client:
        health = request(client, "API", "health")
        if health:
            assert health["status"] == "ok"
            print(f"API: connected ({health['version']})")
        forecast = request(client, "Open-Meteo", "weather/forecast?station=DEN")
        if forecast:
            assert forecast["source"] == "open_meteo" and forecast["hours"]
            print(f"Open-Meteo: {len(forecast['hours'])} forecast hours")
            prediction = request(client, "Local fog model", "predict/fog", data={
                "station": "DEN", "valid_at": forecast["hours"][0]["valid_at"],
            })
            if prediction:
                assert prediction["model_version"] and prediction["explanation"]["contributions"]
                print(f"Local fog model: {prediction['model_version']}")
        else:
            print("Local fog model: skipped for this live check because the forecast was unavailable")
        analysis = request(client, "OSRM and segment risk", "routes/analyze", data={
            "origin": "Denver", "destination": "Vail", "offsets_hours": [0, 3, 6],
        })
        if analysis:
            route = analysis["routes"][0]
            assert route["geometry"] and route["segments"] and len(route["departures"]) == 3
            scored = sum(window["score"] is not None for window in route["departures"])
            print(f"OSRM and segment risk: {len(route['segments'])} sections, {scored}/3 departures scored")
            if not scored:
                failures.append("live segment risk inputs")
        settings = request(client, "Cloud configuration", "assistant/status")
        if settings:
            enabled = [key for key, configured in settings.items() if configured]
            print("Cloud configuration: " + (", ".join(enabled) if enabled else "local-only mode"))
    return bool(failures)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--base-url", default="http://127.0.0.1:8000")
    raise SystemExit(run(args.parse_args().base_url))

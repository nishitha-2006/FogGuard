# Route risk intelligence

Open `/route-risk` from the FogGuard workspace. Choose listed stops or enter WGS84 coordinates as `latitude, longitude`. For example, Denver to Vail is an I-70 route, and custom coordinates work for OSRM-served locations. If OSRM cannot find a routable road within 2 km of either endpoint or cannot connect the endpoints, the API returns a route error.

## Route and passage times

FogGuard requests driving geometry, distance, duration, and up to two additional routes from OSRM using OpenStreetMap data. Alternatives are shown only when OSRM returns them. The first route is the provider's primary result. Routing does not provide live traffic, road closures, or weather-adjusted driving times.

The full route is divided into equal-distance sections, targeting about 20 km and capping at 12 per route. Each section uses the point halfway along its geometry. The service interpolates elapsed time from OSRM edge distances and durations and normalizes them to the route totals. If annotations are absent or incompatible with the geometry, it uses cumulative geographic length to allocate the OSRM duration. The timing method is recorded in the response.

Each departure uses the same OSRM duration with new estimated section passage times. The forecast service requests the next 48 hourly rows at all representative points, with a bounded per-point cache. The closest forecast hour within 30 minutes of passage is selected, with ties going to the earlier hour. Results record the representative point, estimated passage time, selection time, provider, forecast valid time, retrieval time, model version, and warning coverage.

Open-Meteo supplies forecast visibility in meters, preceding-hour precipitation in millimeters, and sustained 10 m wind in km/h. The existing calibrated fog model supplies experimental probabilities when its required physical inputs are available. The model was validated on airport observations, detected only 7 of 148 fog events at its deployed threshold in the 2025 holdout, and has no established validation for road-level forecasts. See the [model evaluation](fog-model-evaluation.md).

The NWS point endpoint supplies current official alerts where it has coverage. An alert contributes only while its onset/effective-to-end/expiry interval covers the expected passage. A future departure can be affected by warnings issued after the current query. A successful empty current warning response is not a forecast of future warning issuance.

## Deterministic score

`route-risk-v1` adds the applicable points below and caps the total at 100. For each factor, use the most severe matching tier. A valid observation outside the listed tiers contributes zero. Rainfall and wind units follow the provider's forecast and the score represents an index, not a probability of an unsafe journey.

| Factor | Points in order of decreasing severity |
| --- | --- |
| Forecast visibility | ≤200 m: 50 · ≤500 m: 40 · ≤1,000 m: 30 · ≤3,000 m: 15 |
| Estimated fog probability | ≥50%: 30 · ≥20%: 20 · ≥5%: 10 |
| Preceding-hour precipitation | ≥10 mm: 20 · ≥2.5 mm: 12 · >0 mm: 5 |
| Sustained wind | ≥65 km/h: 20 · ≥45 km/h: 12 · ≥30 km/h: 6 |
| Current official warning relevant to travel and valid at passage | Warning: 30 · Advisory: 18 · Watch: 10. Apply only the highest. |

Scored official events are alerts whose names end in Warning, Advisory, or Watch and contain fog, snow, winter, blizzard, ice storm, freezing, wind, flood, thunderstorm, or tornado. Other valid alerts remain visible in the segment. The categories are Low (0–19), Elevated (20–44), High (45–69), and Very high (70–100).

- **Complete.** All four core factors and the warning lookup are available. Forecast and warning fetch timestamps must be no more than 15 minutes old. A valid forecast time must be within 30 minutes of estimated passage.
- **Partial.** All core factors are available, and official warning data is missing, outside coverage, or stale. The weather-only score is displayed as a lower bound with `≥`.
- **Insufficient.** Missing core factors, a stale forecast, or a missing suitable forecast hour suppress the segment's score and category. The response names the missing inputs. Any unrated segment also suppresses the overall departure score.

Route risk for a departure is the **maximum segment score**, not an average. The highest scored segment remains visible when other sections are unrated. Departure explanations identify the strongest contributing factors and compare the peak with the first departure when both have complete coverage. The comparison view shows distance, estimated duration, and forecast risk without ranking alternatives by safety.

## Upstream services

The defaults are suitable for local development. Configure `FOGGUARD_OSRM_URL` for a production routing deployment and `FOGGUARD_NWS_USER_AGENT` with your application contact information. See the [OSRM HTTP API](https://project-osrm.org/docs/v26.5.0/http), [OSRM demo service usage policy](https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server), [Open-Meteo forecast fields](https://open-meteo.com/en/docs), and [NWS alerts web service](https://www.weather.gov/documentation/services-web-alerts).

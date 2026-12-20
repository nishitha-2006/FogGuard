# Phase 1 API contracts

The API is rooted at `/api`. The running backend generates Swagger UI at `/docs` and typed schemas at `/openapi.json`.

| Method and path | Input | Response |
| --- | --- | --- |
| `GET /api/health` | None | Service name, API version, and `status: "ok"` |
| `GET /api/overview` | None | Corridor name, weather observations, and alerts |
| `POST /api/routes/plan` | Origin and destination | Sample distance in miles, ordered waypoints, and alerts on the selected segment |
| `POST /api/risk/analyze` | Origin and destination | Segment observations and highest sample severity, or `null` when the segment has no sample alerts |
| `GET /api/analytics` | Optional `hours` query set to 6, 12, or 24, default 12 | Selected window and hourly visibility observations in miles |
| `POST /api/assistant/chat` | `{"message":"How is Vail Pass?"}` with 3–600 characters after trimming | Evidence-based reply when configured, otherwise HTTP 501 |

Route and risk calls share a request body such as `{"origin":"Denver","destination":"Vail"}`. The available stops are Denver, Idaho Springs, Georgetown, Silverthorne, and Vail. Origin and destination must differ. Route distance and geometry come from the fixed scenario, and alerts are filtered to the requested segment in either direction.

Weather, route, risk, and analytics responses include `source: "development_sample"` and an ISO 8601 `observed_at` timestamp in UTC. The UI displays sample timestamps in Mountain Time.

Invalid requests receive HTTP 422 with a Pydantic validation `detail` array. Unexpected server failures receive HTTP 500 with a generic JSON `detail` string.

## Phase 2 forecasts and predictions

| Method and path | Input | Response |
| --- | --- | --- |
| `GET /api/weather/forecast` | Optional `station`, default `DEN` | Open-Meteo hourly forecasts with station metadata, UTC valid times, retrieval time, and `null` where a value is unavailable |
| `POST /api/predict/fog` | `station` and a timezone-qualified `valid_at` from the forecast response | Calibrated fog probability, visibility category, risk band, actual forecast row, model version, and local TreeSHAP contributions |
| `GET /api/predict/model-info` | None | Deployed model, dataset and splits, thresholds, both test summaries and confusion matrices, and feature importance |

The supported stations are `DEN`, `BJC`, `APA`, `EGE` and `ASE`. A request body is shaped like `{"station":"DEN","valid_at":"<UTC hour from /api/weather/forecast>"}`. The API returns up to 25 upcoming hours. Weather values are degrees Celsius, relative humidity percent, wind kilometers per hour, preceding-hour precipitation millimeters, and visibility meters. The model excludes provider visibility from its features.

An expired or unavailable hour returns HTTP 422. Provider failure, malformed provider data, unavailable model, or incomplete model inputs return HTTP 503 with a `detail` object containing `code`, `message`, and `missing_fields`. Failed provider calls are not cached, and expired forecasts are not used as fallback. SHAP contributions explain the raw model score while the displayed probability is calibrated separately.

Read the [Open-Meteo forecast documentation](https://open-meteo.com/en/docs) and [held-out evaluation](fog-model-evaluation.md) for units, provenance, and scope.

## Phase 3 route risk

| Method and path | Input | Response |
| --- | --- | --- |
| `GET /api/routes/alternatives` | `origin` and `destination` query parameters | OSRM routing timestamp, resolved endpoints, route geometry, distances in km, and estimated durations in minutes |
| `POST /api/routes/analyze` | Named stops or coordinates, optional `departure_at`, and optional `offsets_hours` | Actual OSRM routes and alternatives where available, representative segment geometry, timed forecast and warning evidence, model probabilities, departure summaries, and highest scored segment |
| `POST /api/risk/calculate` | Segment `expected_at`, forecast valid/retrieval timestamps and weather inputs, fog probability, and optional warning snapshot | `route-risk-v1` score/category, contributing factors, weather and warning freshness, quality status, and missing inputs |

An analysis request can use `{"origin":"Denver","destination":"Vail","offsets_hours":[0,3,6]}`. Optional `departure_at` is a future timezone-qualified timestamp. Its default is the request time. Offsets must be unique whole hours from 0 to 24. The response retains a row for every segment and departure when weather, warning, or model data is incomplete.

For direct scoring, use `forecast_at`, `forecast_retrieved_at`, `fog_probability`, `visibility_m`, `wind_speed_kmh`, and `precipitation_mm`. The optional warning data comprises `warning_status`, `warnings_retrieved_at`, and a list of alerts with `event`, `severity`, `headline`, `starts_at`, and `ends_at`. Direct scoring applies the same deterministic rules to supplied evidence.

Invalid endpoints or times return HTTP 422. Unroutable trips return HTTP 404 and OSRM failures return HTTP 503. Weather and model failures after routing produce structured insufficient-data states in the route result. A scored result with missing official warnings is a lower bound. See the [risk rules and source details](route-risk.md).

## Phase 4 agent and monitoring

| Method and path | Input | Response |
| --- | --- | --- |
| `GET /api/assistant/status` | None | Configuration flags for agent, monitoring, and SNS |
| `POST /api/assistant/chat` | `message` and optional `history` of up to six previous user messages, with access bearer token | Server-rendered answer, status, model identifier, and tool evidence with source and retrieval time where available |
| `GET /api/monitoring/journeys` | Access bearer token, optional `limit` | Journeys owned by the verified Cognito subject |
| `POST /api/monitoring/journeys` | Access bearer token, endpoints, check interval, threshold, escalation delta, and email preference | A validated, scheduled primary-route subscription |
| `POST /api/monitoring/journeys/{journey_id}/pause` | Access bearer token | The caller's paused journey |
| `GET /api/monitoring/alerts` | Access bearer token, optional `limit` | The caller's recent alert history and SNS states |

Email subscriptions require a current matching Cognito ID token in `X-FogGuard-Identity` with a verified email claim. Every monitoring record is scoped by the subject from the verified access token. The API returns HTTP 401 for invalid tokens, 403 for an identity/email mismatch, 404 for a missing or other-account journey, and 503 for unavailable cloud dependencies. The assistant responds with HTTP 501 when Bedrock has not been configured.

The worker treats published SNS messages as accepted by SNS. See the [cloud architecture](cloud-agent.md) for score baselines, leases and retries.

## Release origin policy

Same-origin requests through the development or Nginx proxy need no CORS entry. For separate hosting, set `FOGGUARD_CORS_ORIGINS` to the exact HTTPS frontend origin. HTTP is restricted to loopback origins in the allowlist. The allowed request headers include content type, the Cognito access bearer token, and the verified-identity header used only for email subscriptions.

# Phase 1 API contracts

The API is rooted at `/api`. The running backend generates Swagger UI at `/docs` and typed schemas at `/openapi.json`.

| Method and path | Input | Response |
| --- | --- | --- |
| `GET /api/health` | None | Service name, API version, and `status: "ok"` |
| `GET /api/overview` | None | Corridor name, weather observations, and alerts |
| `POST /api/routes/plan` | Origin and destination | Sample distance in miles, ordered waypoints, and alerts on the selected segment |
| `POST /api/risk/analyze` | Origin and destination | Segment observations and highest sample severity, or `null` when the segment has no sample alerts |
| `GET /api/analytics` | Optional `hours` query set to 6, 12, or 24, default 12 | Selected window and hourly visibility observations in miles |
| `POST /api/assistant/chat` | `{"message":"How is Vail Pass?"}` with 3–600 characters after trimming | HTTP 501 and a JSON `detail` string explaining availability |

Route and risk calls share a request body such as `{"origin":"Denver","destination":"Vail"}`. The available stops are Denver, Idaho Springs, Georgetown, Silverthorne, and Vail. Origin and destination must differ. Route distance and geometry come from the fixed scenario, and alerts are filtered to the requested segment in either direction.

Weather, route, risk, and analytics responses include `source: "development_sample"` and an ISO 8601 `observed_at` timestamp in UTC. The UI displays sample timestamps in Mountain Time.

Invalid requests receive HTTP 422 with a Pydantic validation `detail` array. Unexpected server failures receive HTTP 500 with a generic JSON `detail` string.

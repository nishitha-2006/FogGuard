# FogGuard

FogGuard Phase 1 is a winter travel workspace with a responsive React frontend and a FastAPI backend. The walkthrough covers five stops on Colorado’s I-70 corridor. The API identifies its fixed scenario as `development_sample`, and the UI labels it as a development sample. Route geometry and observations are illustrative and unsuitable for real travel decisions. The assistant validates messages and returns HTTP 501 until an AI provider is connected.

## Repository

| Directory | Contents |
| --- | --- |
| `frontend/` | React, TypeScript, Vite, Tailwind, React Router, React Leaflet, and Recharts |
| `backend/` | FastAPI application, Pydantic contracts, CORS settings, and scenario fixtures |
| `ml/` | Reserved for model development |
| `dataset/` | Scenario and dataset notes |
| `aws/` | Reserved for deployment infrastructure |
| `docs/` | API reference |
| `tests/` | FastAPI contract and behavior tests |

## Run locally

Install Node.js 20 or later and Python 3.11 or later. Open two terminals from the repository root.

**Terminal 1 — FastAPI on port 8000**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

On macOS or Linux, use `./.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

**Terminal 2 — Vite on port 5173**

```sh
cd frontend
npm ci
npm run dev
```

Open the [landing page](http://localhost:5173) or go straight to the [dashboard](http://localhost:5173/dashboard). The API exposes a [health check](http://127.0.0.1:8000/api/health) and [OpenAPI docs](http://127.0.0.1:8000/docs).

Vite proxies `/api` to `http://127.0.0.1:8000` by default. For a separately hosted API, set `VITE_API_BASE_URL` to its base URL before starting or building Vite and set `FOGGUARD_CORS_ORIGINS` to a JSON array containing the frontend origin. See the example environment files in both app directories. A static host should serve `index.html` for frontend routes and either proxy `/api` or use the separately hosted API configuration. The default base map uses OpenStreetMap tiles and requires an internet connection. To use a different provider, configure `VITE_MAP_TILE_URL` and `VITE_MAP_ATTRIBUTION` together. See the [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/) for the default service. The sample overlay and controls still work if tiles cannot load.

## Checks

From the repository root on Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
npm --prefix frontend run build
```

The frontend build runs strict TypeScript checking before bundling. The API tests cover health, CORS, sample provenance, route direction and filtering, input validation, analytics windows, and the assistant response.

See [API contracts](docs/api.md) for the endpoint list and payloads.

## Landing artwork

The built-in image generation tool created [winter-pass.jpg](frontend/public/winter-pass.jpg) with this prompt:

> Cinematic photorealistic wide website hero backdrop for FogGuard, an alpine winter travel platform. From an elevated roadside, a sinuous two-lane paved highway curves toward a distant pass through snow-dusted dark spruce forests in the Colorado Rockies. Deep blue-hour light, steel blue mountain silhouettes, layered drifting fog with realistic atmospheric depth, thin cold snow on roadside, wet asphalt. The curving road and detail draw the eye on the right half, with left third shadowed and quiet for white page text. Subdued midnight navy and glacial blue palette with subtle silver highlights, editorial photography. 16:9 wide composition. No cars, people, text, lettering, graphics, logos, or watermark.

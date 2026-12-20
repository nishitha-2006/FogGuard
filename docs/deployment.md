# Deploy FogGuard

## Local release preview

Use [the development commands](../README.md#run-locally) and open `http://localhost:5173`. The versioned model is included in the repository. Forecast, routing, tiles, and official warning retrieval need access to their respective upstream providers.

To run the production container layout on a Docker Linux host, use Docker Compose 2.24 or later:

```sh
docker compose config --quiet
docker compose up --build -d
docker compose ps
curl -f http://127.0.0.1:8080/api/health
```

The Nginx container serves the React build with client-side route fallback and forwards `/api` to the private FastAPI container. The published port binds to loopback. For public deployment, put a TLS reverse proxy or load balancer in front of port 8080 and register its exact HTTPS `/assistant` callback in Cognito. Keep the FastAPI service private behind the web tier. The app containers and Lambda worker use distinct Dockerfiles. See [Compose environment file support](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/).

A static host can instead serve `frontend/dist` after `npm ci && npm run build`. Configure SPA fallback, and set an HTTPS API origin via `VITE_API_BASE_URL` before building. Allow that site's exact origin on FastAPI. The Docker Compose configuration passed local schema resolution. Container builds and ingress still require a working Linux Docker engine or deployment host.

## Environment

| Runtime | Setting | Meaning |
| --- | --- | --- |
| FastAPI | `FOGGUARD_CORS_ORIGINS` | JSON list of exact HTTPS origins or HTTP loopback origins. Use `[]` for same-origin-only hosting. |
| FastAPI / Lambda | `FOGGUARD_OPEN_METEO_URL`, `FOGGUARD_OSRM_URL`, `FOGGUARD_NWS_ALERTS_URL` | Provider endpoints. Defaults are public services. Keep deployer-controlled HTTPS endpoints and configure a suitable routing service for public traffic. |
| FastAPI / Lambda | `FOGGUARD_NWS_USER_AGENT`, `FOGGUARD_WEATHER_CACHE_SECONDS` | NWS app identity/contact and forecast cache lifetime. |
| FastAPI / Lambda | `FOGGUARD_MODEL_PATH` | Trusted local model artifact when S3 is unconfigured. |
| FastAPI / Lambda | `FOGGUARD_MODEL_BUCKET`, `FOGGUARD_MODEL_KEY`, `FOGGUARD_MODEL_SHA256`, `FOGGUARD_MODEL_VERSION_ID` | Trusted S3 object identity and digest. The version ID is optional. |
| FastAPI / Lambda | `FOGGUARD_AWS_REGION`, `FOGGUARD_MONITOR_TABLE`, `FOGGUARD_SNS_TOPIC_PREFIX` | AWS region, DynamoDB table, and private SNS topic prefix. |
| FastAPI | `FOGGUARD_BEDROCK_MODEL_ID`, `FOGGUARD_COGNITO_ISSUER`, `FOGGUARD_COGNITO_CLIENT_ID` | Converse-enabled Bedrock model and verified user-pool identity settings. |
| Vite build | `VITE_API_BASE_URL` | Optional separate HTTPS API origin. Leave unset for the same-origin proxy. |
| Vite build | `VITE_COGNITO_DOMAIN`, `VITE_COGNITO_CLIENT_ID`, `VITE_COGNITO_REDIRECT_URI` | Public SPA sign-in settings. |
| Vite build | `VITE_MAP_TILE_URL`, `VITE_MAP_ATTRIBUTION` | Optional map provider and its attribution. |
| Compose | `FOGGUARD_WEB_PORT` | Loopback port for the web container, default 8080. |

Development reads `backend/.env` and `frontend/.env`. Compose also reads the optional backend file for runtime settings, while its frontend build arguments come from the shell or root Compose environment file. Use IAM roles or short-lived AWS profiles. Keep credentials out of source, browser settings, and container build arguments. See [AWS deployment and live smoke steps](../aws/README.md).

## Release checks

```sh
python -m pip install -r backend/requirements-dev.txt
python -m pytest -q
npm --prefix frontend ci
npm --prefix frontend run build
cd frontend
npx playwright-core install chromium
npm run test:e2e
```

Set `FOGGUARD_TEST_PYTHON` to an existing virtual environment executable if `python` points elsewhere. Set `FOGGUARD_TEST_CHROME` to an installed Chrome executable to skip downloading Chromium. The browser runner starts its own test servers on ports 5180 and 8011.

With the ordinary API running, use `python scripts/live_smoke.py --base-url http://127.0.0.1:8000` to test actual provider availability independently of the deterministic tests. Follow the account smoke steps after enabling AWS. Treat the deployed HTTPS origin as the public link only after testing it in a signed-out browser.

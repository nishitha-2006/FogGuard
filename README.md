# FogGuard

FogGuard helps Colorado mountain drivers compare routes and departure times using forecast conditions along the drive. Pick two stops, see which segments contribute most to forecast risk, and inspect the evidence before deciding whether to leave or wait.

[Demo script](submission/demo-script.md) · [Submission checklist](submission/checklist.md) · [QA report](docs/testing-audit.md) · [Screenshots](docs/screenshots/README.md)

## The problem

A forecast for the starting point tells a driver little about what they may encounter at a mountain pass an hour later. A driver comparing routes needs to know where poor visibility, wind, precipitation, or an official warning could coincide with their arrival.

## How FogGuard helps

- **Compare the drive you expect to take.** OSRM supplies route alternatives, distance and travel estimates. FogGuard estimates segment passage times and matches them to hourly Open-Meteo forecasts.
- **Inspect what drives each score.** The backend combines forecast visibility, wind, precipitation, an experimental fog estimate and available National Weather Service warnings. The map exposes segment details, timestamps, and missing inputs. Partial scores are provisional lower bounds. Insufficient evidence is shown as unrated.
- **Compare departure windows.** Start now or choose a future departure, then compare projected weather along the route. The assistant page also offers **Route evidence**, a deterministic departure comparison that uses the same route API without an AWS session.
- **Explore the fog model.** The Weather Intelligence page shows airport forecasts, fog probabilities, held-out metrics and signed SHAP contributions. The development sample offers a repeatable I-70 walkthrough when providers are unavailable.

![FogGuard live route evidence panel](docs/screenshots/route-evidence-live.png)

*Denver to Golden captured from the local app using public providers. The Route evidence panel ran without a Bedrock session.*

## Architecture and technologies

```mermaid
flowchart LR
    Browser["React, TypeScript, Leaflet, Recharts"] --> API["FastAPI and Pydantic"]
    API --> OSRM["OSRM routing"]
    API --> Forecast["Open-Meteo forecast and NWS warnings"]
    API --> Model["XGBoost fog model and SHAP"]
    API --> Risk["Deterministic segment risk"]
    Risk --> Browser
```

Vite serves the React app and proxies local API calls. FastAPI validates route input, manages provider requests and runs model inference. The training pipeline compares Random Forest and XGBoost on chronological splits of Colorado airport observations. Tailwind CSS styles the interface. Pytest and Playwright exercise the API and browser. [Architecture](docs/architecture.md) · [API contracts](docs/api.md) · [Risk methodology](docs/route-risk.md) · [Model evaluation](docs/fog-model-evaluation.md)

## AWS design and verification status

| Scope | What has been verified |
| --- | --- |
| Live local application | Public OSRM routes and Open-Meteo forecasts, trained fog inference in FastAPI, segment and departure scoring, and the non-Bedrock route evidence panel. |
| Local AWS open-source and fixture tests | The actual Strands Agents loop selects and runs a FogGuard tool against scripted model responses. Other controlled tests cover Cognito token handling, model download integrity, journey and alert records, worker execution, and notification retries. |
| Designed and implemented for AWS deployment | S3 stores the pinned model and dataset. Cognito provides sign-in. DynamoDB stores journeys, due checks and alert history. Strands calls Bedrock Converse for tool selection. EventBridge Scheduler would invoke an ECR-packaged Lambda worker, which writes CloudWatch logs and can publish SNS email alerts. |
| Pending live verification | There is no deployed stack, hosted Cognito login, live Bedrock response, scheduled Lambda run, or SNS email delivery in this submission package. The template starts with its schedule disabled. |

Jury-facing materials distinguish local Strands execution from the controlled AWS responses it receives. [AWS architecture](docs/cloud-agent.md) · [AWS deployment status](docs/aws-deployment-report.md)

## Run locally

Use Python 3.11 and Node.js 20 or newer. Open both terminals at the repository root. The local app needs no AWS credentials. Initial dependency installation and live provider features need internet access.

**Terminal 1**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Use `./.venv/bin/python` on macOS or Linux. The trained model is bundled at `ml/artifacts/fog_model.joblib`.

**Terminal 2**

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev -- --strictPort
```

Use `npm` in place of `npm.cmd` on macOS or Linux. Open the [app](http://localhost:5173), [proxied health check](http://localhost:5173/api/health), or [OpenAPI docs](http://127.0.0.1:8000/docs).

For a quick demonstration, open [Live route risk](http://localhost:5173/route-risk), enter **Denver** and **Golden**, select **Analyze route**, then select a segment and a departure. Open [Weather intelligence](http://localhost:5173/weather) for DEN fog inference or [Route evidence](http://localhost:5173/assistant?origin=Denver&destination=Golden) for the deterministic comparison. The [sample dashboard](http://localhost:5173/dashboard) remains available if upstream services fail.

Vite proxies `/api` to port 8000. For separate hosting, configure the backend's exact allowed origins and the frontend API base URL. The tracked [backend example](backend/.env.example) and [frontend example](frontend/.env.example) contain placeholders. Keep credentials out of the browser and Git. [Deployment guide](docs/deployment.md) · [AWS setup reference](docs/aws-setup-guide.md)

## Checks

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe scripts/live_smoke.py --base-url http://127.0.0.1:8000
```

For Chrome browser tests, run `npm --prefix frontend run test:e2e` after installing Playwright Chromium or setting `FOGGUARD_TEST_CHROME` to a Chrome executable. On Windows, use `$env:FOGGUARD_TEST_PYTHON = (Resolve-Path .venv/Scripts/python.exe).Path` so the test server loads the pinned model dependencies.

## Limitations

The bundled classifier detected **7 of 148** positive fog observations in the 2025 holdout. Its road-level performance has not been measured. Forecasts may differ from actual roadside conditions, and the route estimate lacks live traffic and road-closure information. The scores support comparison and do not establish that a road is safe. The sample is illustrative. Saved journeys, cloud agent responses and notifications require account-side setup and verification.

## Credits and disclosure

Routing uses OpenStreetMap data through OSRM. Map tiles show contributor attribution. Forecasts, official warnings and historic training observations come from the providers below. The [dataset pipeline](dataset/README.md) and [training guide](ml/README.md) document data preparation and model reproduction. [OpenStreetMap attribution and licensing](https://www.openstreetmap.org/copyright) · [OSRM](https://project-osrm.org/) · [Open-Meteo](https://open-meteo.com/en/docs) · [National Weather Service](https://www.weather.gov/documentation/services-web-alerts) · [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=CO_ASOS)

OpenAI Codex assisted implementation and QA. OpenAI image generation created the [landing artwork](frontend/public/winter-pass.jpg), using a prompt describing a foggy, snow-dusted Colorado mountain highway at blue hour. Frameworks and libraries are listed in the [frontend manifest](frontend/package.json) and [backend dependency files](backend/).

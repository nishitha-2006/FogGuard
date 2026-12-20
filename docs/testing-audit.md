# FogGuard project audit

## Demo verdict

**Ready for a local hackathon walkthrough of live forecasts, fog inference and route comparisons. The complete cloud journey remains unverified.** A Windows workstation ran FastAPI, Vite and Chrome. Open-Meteo, OSRM and OpenStreetMap were reachable during the audit. AWS was unconfigured on this workstation. The bundled fog model detected 7 of 148 positive cases in the 2025 holdout. Present probabilities as experimental estimates and keep that limitation visible during the demo.

**PASS** means the stated result was observed in the named environment. **FAIL** means observed behavior differed from the expectation. **NOT TESTED** means the required environment, account, or condition was unavailable. Controlled upstream tests and AWS emulation are identified explicitly.

## Submission rehearsal

Ran the documented FastAPI command on port 8000 and Vite command on port 5173 using the existing dependency installs. Chrome verified the default proxy, landing page, labeled sample dashboard, and three live Denver–Golden departure rows. The live smoke test returned 25 forecast hours, the bundled fog model and eight route sections with all three windows scored. The focused Strands tool-loop test passed using controlled model and weather inputs. See the [submission checklist](../submission/checklist.md) for remote repository and video status.

## Final demo verification

| Feature tested | Test performed | Expected result | Actual result | Status | Error details | Fix required |
| --- | --- | --- | --- | --- | --- | --- |
| Non-Bedrock route evidence | Submit a valid route in ordinary Chrome and compare response with the display | Render three backend departure scores with source and data quality | Denver to Golden returned two live OSRM routes. The fallback rendered three matching scores without a cloud session | PASS | None | None |
| Fallback invalid route | Submit an unknown stop, then retry with a valid stop in the controlled browser suite | Clear validation, then render real backend scoring against controlled upstream input | Expected 422 messaging and all three scores matched | PASS | Controlled providers used for regression only | None |
| Final local suite | Run Python tests, Chrome suite, production build and template lint | All local checks pass | 51 Python tests, five browser tests, production build and CloudFormation lint passed | PASS | None | None |
| AWS access and container build | Check STS, SAM CLI and Docker Linux engine | Authenticated profile and working build tools | STS exited 255. SAM CLI and Docker Linux engine were unavailable | NOT TESTED | Profile missing, administrator installation and Docker startup pending | Complete the actions in the deployment report |

The [live route evidence screenshot](screenshots/route-evidence-live.png) is separate from the earlier fixture screenshots.

## Setup, browser and security

| Feature tested | Test performed | Expected result | Actual result | Status | Error details | Fix required |
| --- | --- | --- | --- | --- | --- | --- |
| Project dependencies and imports | Checked installed Node dependencies and Python versions, started Vite and FastAPI, generated OpenAPI, ran TypeScript and Vite | Both projects start, import and build | Node packages resolved and the running API exposed 17 operations. Project Python provided scikit-learn 1.8.0, XGBoost 3.2.0 and SHAP 0.51.0. pip check reported no conflicts | PASS | None in the project environment | Use the project virtual environment consistently |
| Global Python | Ran model evaluation and retried the browser suite using the unqualified Python command | The documented project interpreter should be used for both | Global scikit-learn 1.5.1 could not evaluate the serialized Random Forest calibration step. A separate browser retry under global Python could not import boto3. Both checks passed using the project interpreter | FAIL | Incompatible serialized estimator and missing boto3 in global Python | Use the explicit commands below |
| Environment and credentials | Read example settings, checked AWS provider readiness without reading credential values, and searched tracked files for recognizable credential signatures | Public data works without keys and cloud features detect missing configuration | Public integrations worked. AWS provider, region and readiness flags were absent. The tracked-file pattern check returned no matches | PASS | A limited signature scan cannot establish absence of all secret formats | Configure cloud settings only for a staging audit |
| Landing and navigation | Opened the landing page, CTA, tool anchor, feature links, all seven workspace links and 404 return-home | Correct page headings and destinations, accurate capability labels | All destinations resolved. The sample-only banner was reproduced and corrected, with the sample corridor still labeled | PASS | Outdated Phase 1 copy, fixed and retested | None |
| Sample route form | Checked accessible names, swap, both selects, duplicate stop rejection, valid request and cross-links | Short accessible labels and functional route and hazard links | Sample select label issue was reproduced and corrected | PASS | Accessible name included option text, fixed | None |
| Dashboard | Opened and dismissed alerts with Escape, selected an alert and exercised sample map markers, popup, zoom and fit | Controls affect the visible map and alert state | Verified in Chrome. Sample data carries the development label | PASS | None | None |
| Browser console and network | Recorded page errors, failed requests and status codes in Chrome. Requested the browser icon separately | No runtime exceptions or missing static assets on an ordinary visit | No uncaught page errors were observed. A missing favicon was fixed by reusing the brand mark. OpenStreetMap returned HTTP 200 tiles. Dev navigation canceled in-flight requests, and the deliberate invalid route generated a 422 | PASS | Favicon request returned 404 before the fix | None |
| Analytics | Selected 6h, 12h and 24h and hovered the Recharts series | Series and tooltip reflect the selected window | Chart labels updated, each button showed selection and a tooltip appeared | PASS | None | None |
| Layout and keyboard | Visited eight screens at 320, 375, 768 and 1440 CSS px. Checked mobile menu focus, Escape and skip link in the browser suite | No horizontal document overflow and functional focus controls | All eight screens passed width checks. Keyboard coverage passed in the controlled browser suite | PASS | None | None |
| Live map race | Fit route, rapidly zoom in and out, and switch alternatives before the viewport settles | New route and its marker are visible and the marker selects its segment | Reproduced the offscreen marker. After changing the route viewport update, the same sequence preserved the marker, weather tooltip and matching segment details | PASS | Interrupted zoom animation prevented the alternative fit | None |
| Broader accessibility and browser coverage | Screen readers, high zoom, real touch hardware, Safari and Firefox | Controls and charts remain usable in these environments | Chrome and viewport emulation were used | NOT TESTED | No coverage of these environments | Perform the device checks below |
| Python suite | Ran unit, contract and integration tests | All tests pass | 51 passed, including controlled failure paths | PASS | None | None |
| Browser suite | Ran the four existing tests with Chrome | Route, real local model, keyboard and cloud UI fixture pass | All four passed with the project interpreter. Three baseline attempts timed out waiting for the route response. The final run passed all four tests in 30 seconds. A retry used global Python and failed during fixture startup. The runner now checks the real model during startup and reports non-200 POST responses directly | PASS | A 40-second response wait shorter than the app's 45-second request deadline, plus one wrong-interpreter retry | Set FOGGUARD_TEST_PYTHON and rerun if startup is slow |
| Container delivery | Rendered Compose config and checked the Docker daemon | Valid config and working daemon | Compose config parsed. Docker Desktop's Linux engine pipe was missing | FAIL | Cannot build or run the containers on this host | Start Docker Desktop and run the container smoke check |
| Deployment and IAM | Ran cfn-lint against the AWS template and inspected scopes in the template | Lint passes and resource scopes are declared | Lint passed. API, monitor and scheduler policies are separately declared | PASS | Deployed effective permissions were outside this static check | Validate in staging |
| Deployed authorization and public origin | Verify attached IAM policies, hosted CORS and HTTPS SPA reloads | Allowed calls work and unauthorised access is rejected | No staging account or public deployment was verified | NOT TESTED | External configuration required | Verify using deployment steps below |

## API matrix

The 17 operations below were exercised over real local HTTP. The repository's live smoke command also passed for Open-Meteo, the local model and OSRM route risk. Cloud endpoint status rows distinguish readiness and validation from authenticated execution. Controlled failure tests run in the Python suite are shown separately.

| Feature tested | Test performed | Expected result | Actual result | Status | Error details | Fix required |
| --- | --- | --- | --- | --- | --- | --- |
| GET /api/health | Read health and version | 200 and service version | 200, status ok, version 0.4.0 | PASS | None | None |
| GET /api/overview | Load dashboard data | 200 with sample provenance | 200 with development_sample | PASS | None | None |
| GET /api/analytics | Request 24h and unsupported 7h | 200 and 422 respectively | Returned both expected statuses | PASS | None | None |
| POST /api/routes/plan | Submit valid and duplicate sample stops | Labeled sample on success, 422 for duplicate | 200 development_sample and 422 | PASS | None | None |
| POST /api/risk/analyze | Request sample route hazards | Labeled sample response | 200 development_sample | PASS | None | None |
| GET /api/weather/forecast | Request DEN and invalid station XXX | Live UTC-hourly response and 422 for invalid station | 200 with 25 Open-Meteo forecast rows, 422 for XXX | PASS | None | None |
| GET /api/predict/model-info | Read loaded model metadata | 200 with model version and provenance | 200 XGBoost fog-v1-xgboost-b5c24cf941 and IEM archive | PASS | None | None |
| POST /api/predict/fog | Predict live DEN forecast and submit non-hourly time | Bounded probability, categories, SHAP and 422 for invalid hour | 200 from trained model and 422 for non-hourly time. Chrome displayed explanation | PASS | None | None |
| POST /api/routes/analyze | Analyze Denver to Golden, test duplicate offsets and invalid stop | 200 for valid routing, structured 422 for bad inputs | Two routes with three departure windows each, 422 for duplicate offsets and unknown location | PASS | None | None |
| GET /api/routes/alternatives | Retrieve Denver to Golden and unknown origin | OSRM route geometry or structured validation failure | 22.05 km with 416 points and 23.61 km with 505 points. Invalid origin returned 422 | PASS | None | None |
| POST /api/risk/calculate | Send complete, missing-visibility, stale and out-of-range cases | Deterministic score. Missing or stale visibility yields unrated. Invalid probability rejected | Score 84/100 very high for complete input. Missing/stale produced null score and insufficient quality. Invalid probability returned 422 | PASS | These inputs intentionally exercise engine behavior | None |
| GET /api/assistant/status | Check configuration readiness | Report each service accurately | 200 with agent, monitoring and SNS false | PASS | Cloud is unconfigured | Configure staging services |
| POST /api/assistant/chat | Send four prompts and too-short text | Explicit availability response and 422 validation | Four 501 responses explained missing Bedrock. Short input returned 422 | PASS | This verifies the unavailable response only | Execute four prompts against staging |
| GET /api/monitoring/journeys | Attempt a read without Cognito configuration | Reject with structured identity error | 503 identity_unavailable | PASS | Cloud is unconfigured | Execute signed staging read |
| POST /api/monitoring/journeys | Attempt save without Cognito configuration | Reject without changing data | 503 identity_unavailable | PASS | Cloud is unconfigured | Execute signed staging save |
| POST /api/monitoring/journeys/{journey_id}/pause | Attempt pause of a nonexistent test ID without Cognito configuration | Reject before storage update | 503 identity_unavailable | PASS | Cloud is unconfigured | Exercise pause on an owned test journey |
| GET /api/monitoring/alerts | Attempt alert history read without Cognito configuration | Reject with structured identity error | 503 identity_unavailable | PASS | Cloud is unconfigured | Execute signed staging read |
| CORS | Preflight from allowed local origins and a disallowed origin | Allow listed origin only | 200 with matching allow-origin. Disallowed origin returned 400 | PASS | None | Repeat with the deployed frontend origin |
| Provider and model failure behavior | Run controlled tests for timeout, malformed responses, missing inputs, stale forecasts and missing artifact | Structured errors or insufficient state, without invented values | Python tests passed. Browser weather retry recovered after a controlled model-unavailable response | PASS | No claim of a current outage at a public provider | None |

## Model, route and integrated journey

| Feature tested | Test performed | Expected result | Actual result | Status | Error details | Fix required |
| --- | --- | --- | --- | --- | --- | --- |
| Live weather and provenance | Requested actual DEN data, selected a station/hour, refreshed and predicted in Chrome | Coordinate match, UTC forecast timestamps, forecast labels and provider attribution | Live 25-hour forecast, model output and explanation rendered. Predictions identify both model and forecast source | PASS | None | None |
| Holdout metrics and SHAP | Reevaluated both candidates on the genuine archived observation dataset with the pinned project interpreter. Executed local inference on a public forecast | Reproduce report and return signed feature contributions | XGBoost precision 0.2000, recall 0.0473, F1 0.0765, ROC-AUC 0.9782, TN/FP/FN/TP 43,029/28/141/7. Random Forest precision 0.2414, recall 0.1892, F1 0.2121, ROC-AUC 0.9769, matrix 42,969/88/120/28. The recomputed report matched the saved report byte for byte. Local explanation rendered in Chrome | PASS | XGBoost missed 141 positive holdout cases. Live-road accuracy was not measured | Disclose the holdout recall during the demo |
| Live road prediction accuracy | Compare route predictions against independent, time-matched road observations | Quantified false positive and negative rates in deployment conditions | Archive evaluation covers historical airport observations | NOT TESTED | No road-truth dataset was used | Compare against independent road observations before making safety claims |
| OSRM and departure comparisons | Inspect live routes and segment timing, compare alternatives and three departure windows | Independent geometry, duration and backend segment risk | Both live routes had two segments per window. All windows scored zero in this particular sample. Explicit coordinate input returned two real routes, out-of-range latitude returned 422, and a future UTC departure matched passage forecasts at offsets 0, 3 and 6 | PASS | The live sample did not exercise a difference in risk between departure windows | Keep the controlled differing-risk test separate from live coverage |
| Different risk across windows | Control upstream forecast so later travel has different weather | Departure and segment changes reflect the backend, without scoring in React | Browser suite selected the later departure and matched the visible segment score to the backend response | PASS | Controlled forecast fixtures | None |
| Warning with active overlap | Exercise a current official bulletin intersecting the route and passage time | Official warning changes the applicable segment risk | A fresh NWS response was observed with no scored alerts for the selected passage. A separate direct tool request observed a coverage failure that was labeled partial with a lower-bound score. Warning handling also passed controlled tests | NOT TESTED | No active bulletin was demonstrated for the audited live journey | Recheck an active bulletin and match its issuing agency, geographic coverage and validity |
| Journey steps 1–6 | Open frontend, enter stops, retrieve live forecasts, infer fog, inspect segments, compare routes and departures | Live route and weather data feed backend inference and risk, with results visible in Chrome | Ran against the ordinary local API and public providers | PASS | None | None |
| Journey steps 7–10 | Explain risk with Bedrock, save route, monitor and verify alert history/delivery | Tool-backed answer and observable staging state transitions | Local browser fixture exercised PKCE, evidence, subscription confirmation and accepted notification history. The live workflow was blocked at step 7 | NOT TESTED | AWS and Cognito unconfigured | Run the staging journey below |

## Assistant and AWS

| Feature tested | Test performed | Expected result | Actual result | Status | Error details | Fix required |
| --- | --- | --- | --- | --- | --- | --- |
| Strands tool routing and grounding | Run real Strands agent with controlled Bedrock SDK responses, inspect evidence and simulate tool failure | Execute declared tool, preserve evidence, avoid unsupported claims | Weather tool executed in the controlled test. Failed tool produced unavailable evidence. Free-form text with unsupported values was excluded in tests | PASS | Controlled Bedrock responses | None |
| Direct evidence tools | Invoke the production evidence methods for forecasts, fog, routes, risk, departures and official advisories | Results come from actual services and missing monitoring storage is explicit | Six evidence tools returned structured live evidence. On a separate request, incomplete NWS coverage produced an explicit lower-bound result. Listing alerts without storage returned unavailable | PASS | Direct invocation validates tool outputs independently of Bedrock's tool selection | None |
| Live Bedrock intents | Ask safety, DEN fog probability, riskiest Denver–Golden segment and compare departure times | Bedrock selects relevant tools and returns evidence for each | All four got the explicit configuration 501 | NOT TESTED | No Bedrock model, identity or region configured | Validate all four in staging, plus one intentional tool failure |
| Cognito and access control | Run controlled JWT issuer/client/token-use and owner checks plus browser PKCE fixture | Reject invalid identities and isolate records per user | Local tests and browser sign-in fixture passed | PASS | Signatures and login belong to test fixtures | Verify hosted sign-in and owner isolation in staging |
| S3 and DynamoDB | Use AWS SDK against controlled storage. Verify artifact integrity, journey/history persistence, claims and retries | Signed model access, owner-scoped data, stable monitoring state | Local integration tests passed using emulated S3 and DynamoDB | PASS | No deployed service was called | Verify real bucket, object version, digest and staging table |
| Lambda, EventBridge, SNS, CloudWatch | Invoke worker and handler in tests, exercise schedule event shape, publish/retry/dedupe and log handling | A configured schedule starts the check and notification attempts are tracked | Handler and notification workflow tests passed with controlled AWS services | PASS | SDK acceptance in a fixture does not verify inbox delivery | Verify scheduled invoke, stored history, CloudWatch logs and actual receipt |
| AWS deployed services | Check actual S3, DynamoDB, Lambda, EventBridge Scheduler, SNS, CloudWatch and Cognito | Account-side integrations and IAM all verified | AWS credential and region checks false. No live resource was modified | NOT TESTED | Staging access unavailable | Run the steps below |
| SageMaker | Check whether deployment exists | Test only if configured | Local FastAPI served model inference. SageMaker was not configured | NOT TESTED | Not used by this setup | None for this demo |

## Run and repeat

From the repository root on Windows. Use the existing Python 3.11 virtual environment if present. The default Vite server proxies API requests to port 8000. The public provider calls and an initial dependency install require network access.

**Terminal 1**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2**

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

Open the [application](http://localhost:5173) and [API documentation](http://127.0.0.1:8000/docs).

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run build
$env:FOGGUARD_TEST_PYTHON = (Resolve-Path .venv/Scripts/python.exe).Path
$env:FOGGUARD_TEST_CHROME = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
npm.cmd --prefix frontend run test:e2e
.\.venv\Scripts\python.exe scripts/live_smoke.py --base-url http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m ml.evaluate --report (Join-Path $env:TEMP 'fogguard-audit-evaluation.md')
docker compose config --quiet
```

The Chrome path assumes Chrome is installed system-wide. Use the actual executable path or install Playwright Chromium from the frontend directory and leave FOGGUARD_TEST_CHROME unset. The ML evaluation command reads the prepared historical dataset and bundled candidate artifacts. It writes the report to the temporary directory.

## Manual tests still required

1. Test the intended demo venue or deployed origin. Reload the deep links directly over HTTPS. Repeat Denver to Golden and test a future local departure. Exercise pan, zoom and marker details on a real phone and check Safari or Firefox and a screen reader.
2. In a staging AWS account, configure the settings listed in [the AWS guide](../aws/README.md). Check the versioned S3 artifact and digest, Cognito hosted sign-in, live Bedrock access, and effective IAM resource restrictions. Check that a second test user cannot read or pause the first user's journey.
3. In the deployed assistant, ask the four audited questions and compare the tool evidence with the weather and route panels. Exercise a failed tool in staging and verify that the answer explicitly reports the missing evidence.
4. Save a staging journey using a confirmed, owner-controlled email. Run one approved staging check, then allow one EventBridge schedule cycle. Confirm Lambda execution and the result in CloudWatch. Verify DynamoDB state, SNS acceptance, inbox receipt, history in the UI and suppression of duplicate delivery. Pause the staging journey and verify that it stops generating alerts.
5. Start Docker Desktop and run `docker compose up --build` in the development environment. Verify health, SPA reload and the live smoke test against the composed service. Check any deployment URL from a signed-out browser before submitting it.
6. Before demonstrating warning behavior as live, find a current official bulletin affecting the selected route and verify its validity and risk contribution. Explain the holdout recall and the limits of road-level accuracy during the demo.

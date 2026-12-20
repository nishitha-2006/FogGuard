# Winter Hacks release verification

## Completed

- Connected React and FastAPI across the original scenario, weather and ML views, and route-risk planner. Kept the scenario visibly labeled as development data.
- Reused the trained classifier, deterministic route score, OSRM segmentation and ETA logic, source timestamps, and forecast quality states. Improved accessibility with skip navigation, focus return on mobile menu dismissal, and an announced API status.
- Exercised Strands tool selection, checked that fabricated raw model text never becomes evidence, and verified Cognito ownership and verified-email controls.
- Exercised the DynamoDB due queue, S3 artifact integrity, Lambda invocation contract, SNS retry and cancellation, and CloudWatch logging through isolated SDK tests.
- Packaged Nginx and FastAPI containers, Compose configuration, a GitHub Actions workflow, deployment notes, screenshots, and a 91-second narrated MP4 with labeled footage.

## Verification

| Check | Result |
| --- | --- |
| Backend unit and integration suite | 51 passed, including invalid routes, failed upstream requests, stale or missing data, unavailable ML, risk tiers, failed agent tools, AWS failures, auth and notification delivery state. |
| Chrome end-to-end suite | 4 passed. Used the actual FastAPI app and serialized fog model, controlled weather and routing responses, and a separate fixture for Cognito and cloud UI. Includes keyboard navigation and 320, 375 and 768 px layouts. |
| Frontend build and dependency consistency | Production build passed. The Python dependency check reported no broken requirements. |
| Deployment configuration | Docker Compose configuration resolved. The AWS template is tested for scheduler, Lambda and IAM wiring and was separately linted. |
| Credential review | Checked tracked and current source for common credential and private-key patterns without printing the values. Runtime environment files remain outside version control. |
| Real provider smoke | Local API health responded. Open-Meteo and OSRM returned structured upstream-unavailable states in this environment. New live route and forecast measurements could not be verified during this release pass. |
| AWS account smoke | No AWS credential provider or region was configured. Live Bedrock, S3, Cognito, EventBridge, Lambda and SNS delivery are pending a deployed-account check. |
| Public release | Docker’s Linux engine was unavailable for local image builds. The GitHub remote could not be reached due to DNS. The changes and media are prepared locally. Public hosting and remote publication are pending. |

The fixture-backed Chrome tests exercise application logic with known inputs. They do not establish accuracy for live driving. The existing held-out report records the fog model’s low recall and evaluated scope. Forecast-related scores are informational and can remain unrated when evidence is incomplete. [ML evaluation](fog-model-evaluation.md) · [Risk method](route-risk.md)

## Reproduce and publish

- [Run locally, build containers, and configure public hosting](deployment.md).
- [Provision AWS resources and run the account smoke test](../aws/README.md).
- [Review the submission checklist, write-up and video](../submission/checklist.md).

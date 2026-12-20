# FogGuard — Winter Hacks 2026

FogGuard helps a driver answer a practical winter question: how might conditions along my route change if I leave later? It compares forecasts at estimated passage times, including places and times a city forecast would miss.

The app gets route geometry and travel times from OSRM, matches segments to Open-Meteo forecasts, and checks available National Weather Service warnings. A deterministic backend scores the evidence and presents it on an interactive map. A visual departure comparison and a non-Bedrock evidence panel show the same underlying results. The experimental XGBoost fog model uses historical Colorado airport observations and SHAP explanations. It detected seven of 148 positive holdout observations, so FogGuard presents the output as a planning aid.

**AWS use.** The project executes the AWS open-source Strands Agents library locally. A test runs the tool loop with scripted model responses and controlled weather inputs, then verifies that the answer uses executed tool evidence. The rules allow an AWS open-source path. The AWS deployment design uses Bedrock for model calls, Cognito for identity, S3 and DynamoDB for storage, and EventBridge, Lambda, ECR, SNS and CloudWatch for scheduled checks and notifications. Those account integrations remain unverified.

**Built with** React, TypeScript, Leaflet, Recharts, FastAPI, scikit-learn, XGBoost, SHAP and Strands Agents. **AI tools used** include OpenAI Codex for implementation and QA and OpenAI image generation for the landing artwork. [Sources and credits](../README.md#credits-and-disclosure)

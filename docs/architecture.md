# FogGuard architecture

```mermaid
flowchart LR
    Traveler[Web browser] --> Edge[Nginx or Vite proxy]
    Edge --> Web[React SPA]
    Web -->|Non-Bedrock route evidence| Api
    Edge --> Api[FastAPI]
    Traveler -->|PKCE| Cognito[Amazon Cognito]
    Api -->|Route and edge travel times| OSRM[OSRM and OpenStreetMap]
    Api -->|Hourly forecasts| OpenMeteo[Open-Meteo]
    Api -->|Current official alerts| NWS[National Weather Service]
    Api --> Fog[Calibrated fog classifier]
    Api --> Rules[Deterministic route-risk rules]
    Api --> Agent[Strands tools]
    Agent <--> Bedrock[Bedrock Converse]
    Agent --> Api
    Data[Historical ASOS and METAR data] --> Training[Chronological train, validation and holdout]
    Training --> Artifacts[S3 dataset and pinned model]
    Artifacts --> Fog
    Api <--> Store[(DynamoDB journeys and alert outbox)]
    Scheduler[EventBridge Scheduler initially disabled] --> Worker[Lambda monitoring]
    ECR[Amazon ECR worker image] --> Worker
    Worker --> Rules
    Worker --> Fog
    Worker <--> Store
    Worker --> SNS[Private SNS topics]
    Worker --> Logs[CloudWatch]
```

The frontend renders forecast provenance and backend scores. The assistant selects tools, while the same services used by the direct route and weather pages provide the evidence. Model risk uses the trained classifier with historical holdout metrics. The route risk index combines it with visibility, precipitation, wind, and available official alerts.

The non-Bedrock route evidence panel renders deterministic departure explanations from the existing route endpoint. It does not perform any account or monitoring writes. The AWS portion of the diagram describes the staging design, with live verification tracked in the [deployment report](aws-deployment-report.md).

See the [API contracts](api.md), [scoring rules](route-risk.md), [model report](fog-model-evaluation.md), and [AWS monitoring design](cloud-agent.md).

# Evidence-based travel assistant and monitoring

```mermaid
flowchart LR
    UI[React assistant and monitoring] -->|PKCE sign-in| ID[Amazon Cognito]
    UI -->|Cognito JWT| API[FastAPI]
    API --> Agent[Strands agent]
    Agent <--> B[Amazon Bedrock Converse]
    Agent --> Tools[Forecast, routing, fog, risk, departures, NWS and alert tools]
    Tools --> Services[Existing FogGuard services]
    API --> D[(DynamoDB journeys and alert outbox)]
    Services --> S3[(S3 pinned fog model and datasets)]
    E[EventBridge Scheduler] --> L[Lambda monitor]
    L --> D
    L --> Services
    L --> N[Private SNS topics]
    L --> W[CloudWatch logs]
```

## Evidence and access boundaries

Bedrock chooses which tool to call and which recorded evidence IDs to feature. The API builds factual answer text from server-side tool results. A model-written measurement, score, route, or warning is never rendered as evidence. If a tool fails, its activity shows the unavailable source. If Bedrock fails after a tool succeeds, the reply can return those verified results. The direct forecast and route pages remain available independently.

The frontend sends the previous six user questions as context for a follow-up. They contain conversation intent only. The agent fetches current evidence for each new answer. Tool responses include source, retrieval time where available, forecast or route data, and current input coverage. The alert tool can read a user's own records or propose a draft for the user to confirm.

Authentication uses Cognito PKCE and server-side JWT signature, issuer, client, expiry, and token-use checks. Every monitoring lookup and update is scoped by the authenticated subject. For email alerts the server verifies a matching signed ID token with a verified email. SNS topics are isolated by authenticated subject and verified destination. The browser never holds AWS credentials. The application does not log prompts, tokens, email addresses, or route names in cloud-operation logs.

## Scheduled checks and delivery

A subscription monitors the current OSRM primary route for its selected endpoints. It stores a due time, check interval, score threshold and escalation amount under the signed-in user's DynamoDB partition. The shared EventBridge Scheduler wake-up is every 15 minutes. Lambda queries the sparse due-time index and conditionally leases records to avoid concurrent processing. Each check reruns the route, forecast, fog model, warning lookup, and deterministic score. Unrated results are recorded without replacing the last scored baseline.

The first scored breach, a later threshold crossing, or a qualifying increase while above the threshold creates an alert. A partial score can qualify when its documented weather-only lower bound meets the threshold. A DynamoDB transaction stores the result and alert outbox record together. The delivery worker publishes pending events after commit. SNS failures retry on later scans and remain visible in history. Paused journeys are removed from the queue, and pending alerts are cancelled when the worker observes the pause. An already in-flight SNS publish can complete.

SNS Standard is at-least-once. If a publish is accepted immediately before a worker interruption, a retry can produce a duplicate bearing the same alert ID. The UI marks a successful publish as accepted by SNS. Inbox delivery requires confirmation and delivery by the subscriber's email provider.

The S3 model resolver checks the configured SHA-256 before the trusted joblib file is loaded. Keep bucket write permissions restricted to model operators. This architecture uses FastAPI and Lambda inference with the genuine Phase 2 model, with Bedrock reserved for tool selection.

See [AWS setup and account smoke test](../aws/README.md), [API contracts](api.md), and [route score methodology](route-risk.md).

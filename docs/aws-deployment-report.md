# FogGuard AWS deployment report

## Status and approval

**Pre-deployment.** Workload region is Mumbai (`ap-south-1`). The requested CLI profile is `fogguard-dev`. AWS CLI v2.44.5 is installed for the current Windows user. STS exited 255 because the profile was absent. No STS identity, account credit balance, model access, or effective AWS permissions have been verified. The signed SAM installer is ready for the Windows administrator prompt. Docker Desktop is installed and its Linux engine is unavailable. No paid operation, stack, model invocation, artifact upload, subscription, or public hosting was created. Account credits and Free Tier eligibility are unknown. The deployment is gated on a confirmed identity, an account-specific review, and explicit approval.

The Scheduler resource now starts **DISABLED**. This change is in the existing template and does not affect local development. Enabling it for a live test is a separate approval.

## Proposed Mumbai stack

| Component | Planned resources or account configuration | Verification |
| --- | --- | --- |
| S3 | Private TLS-only versioned encrypted bucket, bucket policy, then trained model, prepared dataset and manifest via the existing publisher | Local artifact files exist. Real upload, object version, digest verification and role-limited retrieval pending |
| DynamoDB | On-demand journey and alert table, `DueIndex`, encryption and point-in-time recovery | Moto and SDK tests. Hosted save, load, pause, history and isolation pending |
| Cognito | Invitation-only user pool, public authorization-code/PKCE client and hosted domain. Start with loopback callback `http://localhost:5173/assistant` | JWT and browser fixtures. Invitation, verified email, sign-in and sign-out pending |
| Bedrock and Strands | Proposed Amazon Nova Lite APAC inference profile. Confirm profile and allowed foundation-model ARNs from AWS before configuring `BedrockAllowedResources` and the runtime model ID | Strands tool loop tested against SDK responses. Account availability, real invocation and tool evidence pending |
| Lambda and ECR | Linux x86-64 Python 3.12 worker image in a regional ECR repository. Lambda configured for 2 GiB memory, a five-minute timeout and one reserved concurrent execution | Handler tested locally. Docker build, registry push and real invocation pending |
| EventBridge Scheduler | One schedule group, one 15-minute schedule initially disabled, and a role that can invoke the worker | Template lint and controlled contract test. Actual scheduled invocation requires separate approval |
| SNS | Per-user topic created only when a user opts in with verified email. Runtime can create and subscribe. Worker publishes | Local SDK tests. Subscription confirmation and inbox delivery pending |
| CloudWatch | Worker log group with 30-day retention and a scoped stream-write policy | Local logs asserted. Ingestion and deployed-worker evidence pending |
| CloudFormation and IAM | SAM deployment, worker and scheduler roles, and separate managed FastAPI runtime policy. SAM may provision deployment support storage and an image repository | Template lint. Actual role grants, account quotas and policy restrictions pending |

The stack does not include public web hosting or a SageMaker endpoint. Vite and FastAPI can stay local while they connect to the approved stack.

## Bedrock in Mumbai

There is no configured `FOGGUARD_BEDROCK_MODEL_ID`. AWS lists Nova Lite as callable from Mumbai via the geographic inference profile `apac.amazon.nova-lite-v1:0`. The model supports Converse and tool calling. Processing can be routed to other allowed APAC regions. Before approval, read `bedrock:GetInferenceProfile` in Mumbai and use the returned profile ARN and required model ARNs to review IAM and any regional organization restrictions. Live model access and Strands compatibility remain pending. [AWS Nova Lite model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html) · [Amazon Nova Converse](https://docs.aws.amazon.com/nova/latest/userguide/using-converse-api.html)

## Current test results

- **Passed** — 51 Python tests, five Chrome regression tests, TypeScript/Vite production build and local CloudFormation lint.
- **Passed live** — Open-Meteo forecast, local fog model and SHAP, OSRM segment risk, and three backend departure rows rendered in the non-Bedrock evidence panel. The [screenshot](screenshots/route-evidence-live.png) uses real public providers.
- **Blocked** — SAM CLI validation/build and the Linux Lambda container build await local installation and a working Docker engine. All AWS endpoint checks await an authenticated account.

## Environment and account checks

Backend cloud settings are currently absent. After deployment, populate `FOGGUARD_AWS_REGION`, `FOGGUARD_BEDROCK_MODEL_ID`, `FOGGUARD_COGNITO_ISSUER`, `FOGGUARD_COGNITO_CLIENT_ID`, `FOGGUARD_MONITOR_TABLE`, `FOGGUARD_SNS_TOPIC_PREFIX`, and the S3 bucket, key, SHA-256 and optional version ID from actual outputs. The browser needs only the public `VITE_COGNITO_DOMAIN`, `VITE_COGNITO_CLIENT_ID`, and callback configuration. Leave `VITE_API_BASE_URL` unset for the local Vite proxy. No credential or fabricated resource ID was written. The exact mapping is in the [AWS setup guide](aws-setup-guide.md).

Use `fogguard-dev` with a short-lived IAM Identity Center session. In `aws configure sso`, the access portal's SSO region can differ from the **CLI default client region**, which should be `ap-south-1`. Use an assigned account role, then verify it privately. [AWS CLI SSO setup](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html)

```powershell
aws configure sso --profile fogguard-dev
aws sts get-caller-identity --profile fogguard-dev --region ap-south-1
```

After login, use read-only checks for identity, Bedrock profile, CloudFormation visibility, and regional Lambda quota. The worker's one reserved execution requires room above the account's 100 unreserved units. Deployment also needs approved CloudFormation and SAM packaging access, scoped ECR image publication, scoped artifact publication and role passing. Do not attach broad permissions just to pass a check. Actual missing actions must be determined from the active role and specific AWS permission errors. [Lambda concurrency](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html)

## Pre-deployment cost review

No AWS bill was observed. For one short staging demo, use **US$5 before credits and tax as a provisional budget target**, subject to the Mumbai rates, quotas and account allowances. This is a planning allowance, not a quote or a spending cap. Review the actual account and pricing before approving deployment. A small scenario to price is one retained image under 2 GB, under 100 MB of versioned S3 data, under 100 MB of DynamoDB data plus PITR, 10 manual Lambda runs of 30 seconds at 2 GiB (600 GB-seconds), 100 MB of logs, two test users, ten emails, and 100 agent requests totaling about 1 million input tokens and 100,000 output tokens across tool turns.

The disabled schedule produces no periodic invocations. If enabled for a full 30 days it adds around 2,880 scheduled invocations before retries. At 30 seconds per poll that would be about 172,800 Lambda GB-seconds, plus DynamoDB operations and CloudWatch logs. Persistent cost sources include ECR image storage, S3 versions, DynamoDB storage and PITR, and retained logs. Bedrock, Cognito, SNS, and Lambda also depend on usage. Check credits in AWS Billing. [AWS Pricing Calculator](https://calculator.aws/) · [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) · [Lambda pricing](https://aws.amazon.com/lambda/pricing/) · [ECR pricing](https://aws.amazon.com/ecr/pricing/) · [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)

## Run FogGuard locally

Use two PowerShell terminals from the repository root. The local application can start without AWS configuration.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

```powershell
npm.cmd --prefix frontend run dev
```

Open [FogGuard](http://localhost:5173). For connected development, start FastAPI with the approved temporary profile and configured backend settings after real outputs are available. Keep approval for substantive CloudFormation changes separate from the local build. SAM packaging can write AWS resources before CloudFormation shows its final confirmation.

## Stop or retire the staging deployment

There are no resources from this run to stop. After a future deployment, pause test journeys, confirm the Scheduler state is disabled, and verify no further scheduled checks. Stop the local app with Ctrl+C in each terminal. Before deleting a future stack, verify its account, region and name, review which data must be retained, and obtain approval. The template retains the S3 artifact bucket and DynamoDB table. S3 versions, retained DynamoDB data/PITR, ECR images and runtime-created SNS topics require separate review after stack retirement. Do not delete unrelated or shared deployment support resources.


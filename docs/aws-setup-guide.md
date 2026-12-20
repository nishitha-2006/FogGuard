# FogGuard AWS setup and verification

This guide uses the existing [SAM template](../aws/template.yaml), [artifact publisher](../aws/artifacts.py), and [FastAPI cloud configuration](../backend/app/cloud/runtime.py). The first connected demo can run FastAPI and Vite on your Windows workstation while calling AWS. The SAM stack hosts the scheduled worker. Public web hosting is a separate decision.

**Audit result.** No FogGuard AWS environment values, named SDK profile, region, or resolvable SDK credential provider were present in the audited process. The backend and frontend environment files were absent. AWS CLI and SAM CLI were unavailable on PATH, and the Docker executable could not reach its Linux daemon. The trained model, prepared dataset, and manifest were present. Local SAM template lint passed, all 17 focused AWS and release-configuration tests passed, and the prepared dataset hash matched its manifest. No account resources or live connections were verified or changed.

## Existing integration and resources

| Service | Current code and resource plan | What requires AWS |
| --- | --- | --- |
| Amazon S3 | SAM creates a private, TLS-only, encrypted, versioned artifact bucket. The publisher uploads the dataset, manifest, and model. FastAPI and Lambda download the model and verify its pinned SHA-256 before use. | Deploy the bucket, upload artifacts, and verify object version and the runtime read role. |
| Amazon DynamoDB | SAM creates one on-demand travel table with `DueIndex`, encryption, and point-in-time recovery. It stores owner-scoped journeys, due work, assessments, and alert records. | Deploy the table and exercise save, read, pause, and work leasing under the actual roles. |
| Amazon Cognito | SAM creates an invitation-only user pool, hosted domain and public app client. The SPA uses authorization code with PKCE. FastAPI validates Cognito JWTs and uses the verified email for SNS. | Choose an available domain prefix and configure the callback URL. Invite test users and verify sign-in, email, and record isolation. |
| Amazon Bedrock | Strands in FastAPI uses a non-streaming Converse model to choose tools. FogGuard renders tool evidence. | Select a supported model or inference profile, enable any account access, and grant the FastAPI role scoped `bedrock:InvokeModel`. The template creates the IAM policy, not a model resource. |
| AWS Lambda and Amazon ECR | SAM builds a Linux x86-64 Python 3.12 image containing the worker. Lambda runs that image under its own IAM role. The image reads the artifact from S3. | Build with Docker, push to a deployment-region ECR repository through SAM, deploy Lambda, and verify a real invocation. SAM may also use a separate deployment artifact bucket. |
| Amazon EventBridge Scheduler | SAM creates one shared schedule, a schedule group, and an invocation role. The schedule starts disabled and has a 15-minute interval. It scans for due journeys rather than creating a schedule per subscription. | Deploy with the intended enabled state and confirm a real scheduled invocation. |
| Amazon SNS | FastAPI creates a scoped, private topic and email subscription when an authenticated user explicitly enables email. Lambda publishes qualifying alerts. | Connect the runtime roles, use an owned verified email, confirm the SNS subscription, and verify receipt separately from publish acceptance. |
| Amazon CloudWatch Logs | SAM creates the Lambda log group with 30-day retention. The worker role writes only to that group's streams. | Observe real scheduled and manual invocations in the stack's log group. |
| AWS IAM and CloudFormation | SAM creates worker and scheduler roles and a managed FastAPI runtime policy. It outputs `RuntimePolicyArn`. | Use a separate deployment role and attach the output runtime policy to the role running FastAPI. For local FastAPI, grant equivalent permissions through a dedicated short-lived role/session. |
| Amazon SageMaker AI | Fog inference uses the trained artifact inside FastAPI or Lambda. | No SageMaker endpoint is part of this deployment. |

### Controlled tests and live verification

| Covered locally | Requires a real connection |
| --- | --- |
| Moto and the AWS SDK exercise S3 upload/read and digest checks, DynamoDB journey and alert operations, and SNS publishing and retry behavior. | Bucket policy and role enforcement, deployed table and index, verified subscription and actual email delivery. |
| Strands executes a real tool loop with Bedrock responses supplied by Botocore Stubber. The browser suite supplies controlled Cognito, assistant, and monitoring responses for its cloud flow. | Bedrock account/model access, real tool choice across prompts, Cognito hosted login and JWT validation against the actual pool. |
| The worker handler is directly invoked with controlled dependencies. Scheduler uses a stubbed response. Local log records are asserted. | Container startup in Lambda, automatic Scheduler delivery, and CloudWatch log ingestion. |

The local tests never verify an AWS endpoint. Vite and FastAPI can stay local for the first real AWS verification. Testing Lambda scheduling and deployed IAM permissions requires the stack.

## 1. Local preflight

From PowerShell at the repository root, use the existing project Python environment. Install AWS CLI v2 and AWS SAM CLI from AWS, and start Docker Desktop with its Linux engine before attempting the image build. The following checks do not provision AWS resources. [AWS CLI installation](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) · [SAM CLI installation](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html)

```powershell
aws --version
sam --version
docker version
.\.venv\Scripts\python.exe -m pytest -q tests/test_cloud_agent.py tests/test_cloud_monitoring.py tests/test_release_config.py

$ModelHash = (Get-FileHash ml/artifacts/fog_model.joblib -Algorithm SHA256).Hash.ToLowerInvariant()
$ModelKey = "models/$ModelHash/fog_model.joblib"
$DatasetHash = (Get-FileHash dataset/processed/fog_observations.csv.gz -Algorithm SHA256).Hash.ToLowerInvariant()
$Manifest = Get-Content dataset/processed/manifest.json -Raw | ConvertFrom-Json
if ($Manifest.prepared_sha256 -ne $DatasetHash) { throw 'Prepared dataset does not match its manifest' }
```

## 2. Approve a staging account, region, and budget

Choose one staging account and an AWS region that offers Cognito, Lambda, and your Bedrock model or inference profile. Check your AWS plan and credits in Billing and Cost Management. Create a small budget with actual and forecast alerts if the account supports it. Billing notifications can arrive after charges accrue. [AWS Free Tier](https://aws.amazon.com/free/) · [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html) · [AWS Pricing Calculator](https://calculator.aws/)

Estimate the 15-minute schedule as 96 scheduled attempts per day before retries. Include Lambda request and execution time at the template's 2 GiB memory, Scheduler invocations, DynamoDB table/index usage and point-in-time recovery, S3 object versions, ECR image storage, CloudWatch log ingestion and storage, SNS, Cognito usage, and Bedrock input/output tokens. Start with one test identity and use in-app alerts before enabling email. Local Vite and FastAPI avoid web-hosting charges during verification. [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) · [Lambda pricing](https://aws.amazon.com/lambda/pricing/) · [DynamoDB on-demand pricing](https://aws.amazon.com/dynamodb/pricing/on-demand/) · [EventBridge pricing](https://aws.amazon.com/eventbridge/pricing/)

The checked-in schedule starts `DISABLED`. Enable it only for an explicitly approved Scheduler test or rollout, then disable it when staging is idle. A later deployment reapplies the template's disabled state. Deploying, uploading an image or artifacts, enabling a model, and sending notifications require approval before an assistant executes them.

## 3. Set up short-lived account access and check prerequisites

Use your organization's IAM Identity Center permission set or equivalent temporary role flow. Choose a profile for deployment and a separate restricted profile for application testing. Sign in yourself when AWS opens the browser. The SSO region is the region hosting Identity Center and may differ from the region hosting FogGuard. Keep AWS access keys, SSO tokens, passwords, and JWTs out of `.env`, source, chat, and screenshots. [AWS CLI SSO configuration](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html)

```powershell
$Region = '<approved workload region>'
$Stack = 'fogguard-staging'
$DeployProfile = 'fogguard-deploy'
$AppProfile = 'fogguard-runtime'

aws configure sso --profile $DeployProfile
aws sso login --profile $DeployProfile
aws sts get-caller-identity --profile $DeployProfile --region $Region
aws lambda get-account-settings --profile $DeployProfile --region $Region --query AccountLimit.UnreservedConcurrentExecutions
sam validate --lint --template-file aws/template.yaml --region $Region --profile $DeployProfile
```

Confirm the account and role privately. The template reserves one concurrent Lambda execution. AWS requires capacity to leave 100 unreserved, so the queried capacity must permit one additional reservation. If this blocks a fresh account, resolve the quota or review a staging template adjustment before deployment. [Lambda reserved concurrency](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html)

Select an on-demand Bedrock model or inference profile supported in the workload region with **Converse tool use and structured output compatibility with the project's Strands version**. Record the model ID or inference profile identifier for FastAPI and the IAM ARNs for SAM. For a cross-region profile, include the profile ARN and the required foundation-model ARNs and check destination-region restrictions. A model can require account-level setup, a Marketplace agreement, or a provider use-case submission. Use an account operator for these steps. Give the runtime role only invocation access to the chosen resources. Confirm compatibility later with FogGuard's tool-call smoke test. [Bedrock model catalog and regional availability](https://docs.aws.amazon.com/bedrock/latest/userguide/foundation-models-reference.html) · [Bedrock account and model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) · [Cross-region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html)

## 4. Build and deploy after approval

Use the approved staging parameters. For the initial local demo, use `http://localhost:5173/assistant` as the Cognito callback and sign-out URL. Choose a DNS-compatible available Cognito domain prefix. For public use, set the exact HTTPS callback and sign-out URL through the template. [Cognito app client configuration](https://docs.aws.amazon.com/cognito/latest/developerguide/user-pool-settings-client-apps.html)

```powershell
sam build --template-file aws/template.yaml
sam deploy --guided --template-file .aws-sam/build/template.yaml --stack-name $Stack --profile $DeployProfile --region $Region --capabilities CAPABILITY_IAM
```

Set these parameters when prompted.

| SAM parameter | Value |
| --- | --- |
| `CognitoDomainPrefix` | Approved available prefix for staging. |
| `CallbackUrl` | `http://localhost:5173/assistant` for this walkthrough. |
| `BedrockAllowedResources` | Comma-separated ARNs for the selected model or inference profile and any required destination models. |
| `ModelKey` | The computed `$ModelKey`, using the publisher's default empty prefix. |
| `ModelSha256` | The computed `$ModelHash`. |
| `ModelVersionId` | Leave blank initially. After uploading, a reviewed stack update can pin the version used by Lambda. The SHA-256 remains required. |
| `NwsUserAgent` | FogGuard and an operator contact for National Weather Service requests. |

Select confirmation of CloudFormation changes and approve only the staging change set you reviewed. Guided image packaging can upload artifacts and create deployment support resources before the final change-set confirmation. `--no-execute-changeset` also goes through packaging, so treat it as an AWS write. If using a pre-created ECR repository, map the function logical ID `RouteMonitor` to the approved repository. Keep any saved SAM settings local unless intentionally reviewed for source control. [SAM image deployment and change sets](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/using-sam-cli-deploy.html)

Read the output names and values locally. Use a deployment or artifact-publisher role with `s3:PutObject` limited to the designated model and dataset prefixes. Optional read permission lets the publisher skip a matching existing version.

```powershell
$Outputs = aws cloudformation describe-stacks --stack-name $Stack --profile $DeployProfile --region $Region --query 'Stacks[0].Outputs' --output json | ConvertFrom-Json
$Values = @{}
$Outputs | ForEach-Object { $Values[$_.OutputKey] = $_.OutputValue }
if (-not $Values.ArtifactBucket) { throw 'Staging stack did not return an artifact bucket' }

# Credential selection for this publisher process only.
$env:AWS_PROFILE = $DeployProfile
.\.venv\Scripts\python.exe -m aws.artifacts --bucket $Values.ArtifactBucket --region $Region
Remove-Item Env:AWS_PROFILE
```

Record the publisher's model key, SHA-256, and version ID. Keep the schedule disabled during initial setup. A cold worker that needs inference cannot load the model until the object is present. The artifact bucket and DynamoDB table have retain policies, so they can continue to exist after stack removal.

## 5. Connect the existing local apps to staging

Have the account operator attach `RuntimePolicyArn` to a dedicated deployed FastAPI execution role, or grant equivalent access to the local runtime permission set/profile. Use the deployment role only for deployment and artifact publication. The runtime role can query owner records and create email topics for this stack. The Lambda role reads the due index and publishes alerts. The Scheduler role invokes the designated function. Keep those identities separate.

Populate `backend/.env` using [the backend example](../backend/.env.example). These are configuration values. SDK credentials come from the runtime profile or execution role.

| Backend setting | Value for staging |
| --- | --- |
| `FOGGUARD_AWS_REGION` | Approved stack region. |
| `FOGGUARD_BEDROCK_MODEL_ID` | Selected model ID or inference profile identifier. |
| `FOGGUARD_COGNITO_ISSUER` | `CognitoIssuer` output. This issuer differs from the hosted login domain. |
| `FOGGUARD_COGNITO_CLIENT_ID` | `CognitoClientId` output. |
| `FOGGUARD_MONITOR_TABLE` | `MonitorTable` output. |
| `FOGGUARD_SNS_TOPIC_PREFIX` | `SnsTopicPrefix` output. Can be omitted in local FastAPI while testing in-app-only alerts. The deployed worker receives the prefix through SAM. |
| `FOGGUARD_MODEL_BUCKET`, `FOGGUARD_MODEL_KEY`, `FOGGUARD_MODEL_SHA256` | Matching publisher outputs. Use all three for actual S3 inference. Leaving S3 unconfigured uses the bundled local artifact. |
| `FOGGUARD_MODEL_VERSION_ID` | Optional publisher version ID. Set it for a version-pinned download. |
| `FOGGUARD_NWS_USER_AGENT` | Product name and operator contact. |
| `FOGGUARD_CORS_ORIGINS` | Defaults cover loopback development. For separated hosts set an exact JSON array of approved frontend origins. |

Populate `frontend/.env` using [the frontend example](../frontend/.env.example).

| Frontend setting | Value for staging |
| --- | --- |
| `VITE_COGNITO_DOMAIN` | `CognitoDomain` output. |
| `VITE_COGNITO_CLIENT_ID` | `CognitoClientId` output. |
| `VITE_COGNITO_REDIRECT_URI` | `http://localhost:5173/assistant` for the example. Use the same origin for the entire login flow. |
| `VITE_API_BASE_URL` | Leave unset for Vite's local proxy to port 8000. For separate hosting set the HTTPS FastAPI base URL, without `/api`. |

Invite one or two dedicated staging users through the Cognito pool. Use a test inbox you control and complete the pool's email verification before enabling SNS. Confirm that the app client is public and no client secret is used. Restart Vite after changing its environment. Rebuild when deploying a static bundle.

In the backend terminal, once the operator has assigned the runtime profile:

```powershell
$AppProfile = 'fogguard-runtime'
aws configure sso --profile $AppProfile
aws sso login --profile $AppProfile
$env:AWS_PROFILE = $AppProfile
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

## 6. Verify actual services in order

An HTTP 200 or a configured flag alone has limited meaning. Mark each row complete only after observing its result in staging.

| Check | Expected evidence |
| --- | --- |
| S3 object and model loading | Publisher output shows the version and digest. In a freshly started FastAPI process with S3 settings, `GET /api/predict/model-info` returns the pinned model and `/weather` produces a prediction. The read role has access only to the intended object. |
| Cognito | Sign in from `http://localhost:5173/assistant`, complete the callback and sign out. Confirm that protected endpoints reject anonymous requests. With a second test user, verify user A's journeys are absent and a pause attempt on A's test journey is rejected. Do not paste tokens into a shell or chat. |
| Bedrock | Ask about DEN fog, Denver–Golden route risk, and a 0/3/6-hour departure comparison. Verify each response displays the appropriate executed tool and timestamped source evidence. Compare qualitative claims and numbers with the route/weather screens. |
| DynamoDB | Save a test journey in in-app-only mode and reload it. Check the latest saved assessment. Pause the journey after the workflow smoke test. |
| Lambda and CloudWatch | Invoke the staging function once with an empty event after the test journey is due. Inspect the function result and the `MonitorLogGroup` stream. The invocation runs the due-work scan for the staging table, so keep the staging table isolated. |
| EventBridge Scheduler | Check one naturally scheduled cycle in CloudWatch and correlate it to the journey's next assessment time. A manual Lambda call does not verify Scheduler delivery. |
| SNS | Enable email on a test journey through the UI using the verified inbox. Confirm the SNS subscription. A scored assessment at or above the configured threshold must be the first qualifying check, cross the threshold, or escalate by the configured delta. Verify alert history, publish acceptance, and actual email receipt separately. Low or unavailable risk may mean no alert is due. Wait for a qualifying real forecast rather than injecting data and calling it a live alert. |
| Pause and follow-up | Pause the test journey in the UI. Verify it is no longer scheduled for route checks and retains previously recorded alert history. |

The read-only readiness and log commands below help with diagnosis. Use an operator profile with the appropriate read permissions for CloudWatch.

```powershell
Invoke-RestMethod http://localhost:8000/api/assistant/status
Invoke-RestMethod http://localhost:8000/api/predict/model-info
aws logs tail $Values.MonitorLogGroup --since 30m --profile $DeployProfile --region $Region
```

For an explicitly approved manual invocation, use the staging output and a local result file.

```powershell
$PayloadFile = Join-Path $env:TEMP 'fogguard-staging-monitor-event.json'
$ResultFile = Join-Path $env:TEMP 'fogguard-staging-monitor-result.json'
Set-Content -LiteralPath $PayloadFile -Value '{}' -Encoding ascii
aws lambda invoke --function-name $Values.MonitorFunction --payload "fileb://$PayloadFile" --profile $DeployProfile --region $Region $ResultFile
Get-Content -LiteralPath $ResultFile
```

## 7. End the staging verification deliberately

Pause the test journey. If staging will be idle, disable the approved staging schedule and confirm its state. An operator can do this in EventBridge Scheduler, or apply a reviewed template update so the next deployment retains the intended state. Review the artifact bucket, table/PITR, ECR images, log group, and SNS topics separately before any cleanup. The publisher and stack can leave retained data and runtime-created SNS topics. Confirm retention and deletion approvals before making destructive changes.


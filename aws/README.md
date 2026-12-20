# Deploy FogGuard on AWS

The SAM stack creates a private versioned S3 bucket, DynamoDB travel table, Cognito user pool and public SPA client, scheduled Lambda worker, EventBridge Scheduler schedule, and a CloudWatch log group. FogGuard creates private SNS email topics on the first explicit subscription for a verified address. The existing FastAPI app calls Bedrock through Strands and uses the AWS SDK credential chain.

## Prerequisites

- An AWS account, AWS CLI, SAM CLI, and Docker configured for Linux containers.
- Permissions to deploy the stack, publish the image to ECR, upload artifacts, and provision Cognito users. For local runtime use AWS IAM Identity Center or another short-lived profile. Attach the stack's runtime IAM policy to the role running FastAPI.
- A Bedrock model or inference profile available in your region that supports Converse tool calls. Supply its allowed inference resources as `BedrockAllowedResources`. For a cross-region profile, include the profile ARN and the underlying allowed foundation model ARNs.
- A prepared dataset, manifest, and trusted trained model from Phase 2.

## Build and deploy

Run from the repository root. The artifact publisher uses a SHA-256 content-addressed model key.

```powershell
$digest = (Get-FileHash ml/artifacts/fog_model.joblib -Algorithm SHA256).Hash.ToLower()
$key = "models/$digest/fog_model.joblib"
sam validate --lint --template-file aws/template.yaml
sam build --template-file aws/template.yaml
sam deploy --guided --capabilities CAPABILITY_IAM
```

In the deploy prompts set `ModelKey` to the computed key, `ModelSha256` to the digest, `BedrockAllowedResources` to the model resources, and `NwsUserAgent` to a product name with contact information. Choose an available `CognitoDomainPrefix` and the exact SPA callback URL. Use the build output template when deploying. The default callback is the loopback development URL `http://localhost:5173/assistant`.

Read the CloudFormation outputs and publish the prepared data and model to the output bucket.

```powershell
.\.venv\Scripts\python.exe -m aws.artifacts --bucket YOUR_ARTIFACT_BUCKET --region YOUR_REGION
```

The publisher records the model object key, digest, and S3 version ID. You can supply `ModelVersionId` to the stack on a subsequent deploy to pin the object version in addition to the digest. Until the model upload is available, configured S3 inference returns an unavailable state. The Lambda image does not package a substitute model.

## Configure FastAPI and the SPA

Copy values into `backend/.env` and `frontend/.env` from the corresponding example files. The web process uses the execution role with the `RuntimePolicyArn` managed policy attached or an authorized local profile with equivalent permissions.

| Backend setting | Value |
| --- | --- |
| `FOGGUARD_AWS_REGION` | Stack region |
| `FOGGUARD_BEDROCK_MODEL_ID` | Selected Bedrock Converse model ID or inference profile ID |
| `FOGGUARD_COGNITO_ISSUER` | CognitoIssuer output |
| `FOGGUARD_COGNITO_CLIENT_ID` | CognitoClientId output |
| `FOGGUARD_MONITOR_TABLE` | MonitorTable output |
| `FOGGUARD_SNS_TOPIC_PREFIX` | SnsTopicPrefix output |
| `FOGGUARD_MODEL_BUCKET`, `FOGGUARD_MODEL_KEY`, `FOGGUARD_MODEL_SHA256` | S3 publisher output |
| `FOGGUARD_MODEL_VERSION_ID` | Optional S3 publisher object version |
| `FOGGUARD_NWS_USER_AGENT` | Application name and contact |
| `FOGGUARD_CORS_ORIGINS` | Frontend origins as a JSON array when using a non-default host |

Set `VITE_COGNITO_DOMAIN` and `VITE_COGNITO_CLIENT_ID` from stack outputs. If needed, set `VITE_COGNITO_REDIRECT_URI` to the configured callback and `VITE_API_BASE_URL` to your hosted FastAPI origin. These frontend values are public client configuration. Use the same browser origin when starting login and receiving the callback. For the default callback, open `http://localhost:5173/assistant`.

The user pool is invitation-only. An operator should invite or create users and verify their email according to the organization's identity process. A verified email belonging to the signed-in account is required for SNS email. Users must confirm the SNS subscription message.

Run the backend and frontend using the [root setup instructions](../README.md). The stack runs monitoring in Lambda. Host the existing FastAPI process separately if remote users need the API.

## Account smoke test after deployment

1. Sign in and ask for a Denver-to-Vail departure comparison. Verify tool activity and source timestamps appear.
2. Subscribe to a test journey using your own verified inbox. Confirm SNS email if enabled, or use in-app-only mode to exercise the workflow without email.
3. Invoke `MonitorFunction` with an empty event in staging after approval. Test EventBridge separately after approval to enable its initially disabled schedule. Check `MonitorLogGroup`, the journey's latest assessment, and the alert status if the configured threshold is met. A scheduled scan never accepts user identity from the invocation event.
4. Pause the journey and confirm its due time clears. Previously sent emails remain in alert history.

The model runs inside FastAPI or Lambda with the trusted model artifact. SageMaker model hosting is outside this deployment.

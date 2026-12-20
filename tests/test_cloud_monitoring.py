import asyncio
import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import boto3
import jwt
import pytest
import yaml
from botocore.stub import Stubber
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.testclient import TestClient
from moto import mock_aws

from aws import worker
from aws.artifacts import upload
from backend.app.cloud.artifacts import S3ModelArtifact
from backend.app.cloud.auth import CognitoAuth, Principal
from backend.app.cloud.contracts import JourneyRequest
from backend.app.cloud.monitor import MonitorWorker
from backend.app.cloud.notifications import SnsNotifications
from backend.app.cloud.runtime import Cloud
from backend.app.cloud.storage import ALERT, JOURNEY, MonitorStore, encode
from backend.app.main import app


@pytest.fixture
def aws_services():
    with mock_aws():
        session = boto3.Session(region_name="us-east-1")
        dynamo = session.client("dynamodb")
        dynamo.create_table(
            TableName="fogguard-monitor",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"},
                {"AttributeName": "queue_kind", "AttributeType": "S"}, {"AttributeName": "queue_at", "AttributeType": "N"},
            ],
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
            GlobalSecondaryIndexes=[{
                "IndexName": "DueIndex",
                "KeySchema": [{"AttributeName": "queue_kind", "KeyType": "HASH"}, {"AttributeName": "queue_at", "KeyType": "RANGE"}],
                "Projection": {"ProjectionType": "KEYS_ONLY"},
            }],
        )
        store = MonitorStore(dynamo, "fogguard-monitor")
        sns = SnsNotifications(session.client("sns"), "fogguard-test")
        yield session, store, sns


class RouteChecks:
    def __init__(self, scores):
        self.scores = iter(scores)

    async def analyze(self, request):
        assert request.offsets_hours == [0]
        score = next(self.scores)
        departure = SimpleNamespace(
            score=score, category="high" if score is not None else "unrated",
            data_quality="complete" if score is not None else "insufficient",
            highest_risk_segment=None, segments=[], explanation="Monitoring test assessment.",
        )
        return SimpleNamespace(
            evaluated_at=datetime.now(timezone.utc),
            routes=[SimpleNamespace(departures=[departure])],
        )


def make_due(store: MonitorStore, journey_id: str, now: int):
    store.client.update_item(
        TableName=store.table, Key=encode({"pk": "USER#traveler", "sk": "JOURNEY#" + journey_id}),
        UpdateExpression="SET queue_at = :now", ExpressionAttributeValues=encode({":now": now}),
    )


def test_due_journey_compares_previous_results_publishes_sns_and_preserves_baseline(aws_services, caplog):
    session, store, sns = aws_services
    topic = sns.subscribe("traveler", "traveler@example.com")
    assert sns.subscribe("traveler", "traveler@example.com") == topic
    with pytest.raises(ValueError):
        sns.publish("other-user", topic, {})
    journey = store.create("traveler", JourneyRequest(origin="Denver", destination="Vail"), topic, int(time.time()) - 300)
    monitor = MonitorWorker(store, sns, RouteChecks([20, 72, None, 75]))

    caplog.set_level(logging.INFO, logger="backend.app.cloud.monitor")
    assert asyncio.run(monitor.run())["journeys_checked"] == 1
    assert store.list_records("traveler", ALERT, 10) == []
    make_due(store, journey.id, int(time.time()) - 200)
    assert asyncio.run(monitor.run())["journeys_checked"] == 1
    alerts = store.list_records("traveler", ALERT, 10)
    assert len(alerts) == 1
    alert = alerts[0]
    assert (alert["score"], alert["previous_score"], alert["status"]) == (72, 20, "published")
    assert alert["sns_message_id"]
    make_due(store, journey.id, int(time.time()) - 100)
    asyncio.run(monitor.run())
    current = store.get_journey("USER#traveler", journey.id)
    assert current["latest"]["score"] is None
    assert current["previous_score"] == 72
    make_due(store, journey.id, int(time.time()) - 50)
    asyncio.run(monitor.run())
    assert len(store.list_records("traveler", ALERT, 10)) == 1
    assert store.list_records("different-subject", JOURNEY, 10) == []

    logs = session.client("logs")
    logs.create_log_group(logGroupName="/aws/lambda/fogguard-test-monitor")
    logs.create_log_stream(logGroupName="/aws/lambda/fogguard-test-monitor", logStreamName="test")
    metrics_log = next(record.getMessage() for record in caplog.records if "route_monitor_complete" in record.getMessage())
    logs.put_log_events(
        logGroupName="/aws/lambda/fogguard-test-monitor", logStreamName="test",
        logEvents=[{"timestamp": int(time.time() * 1000), "message": metrics_log}],
    )
    logged = logs.get_log_events(logGroupName="/aws/lambda/fogguard-test-monitor", logStreamName="test")["events"]
    assert len(logged) == 1 and "traveler@example.com" not in logged[0]["message"]


def test_failed_sns_stays_in_outbox_and_pause_cancels_delivery(aws_services, monkeypatch):
    _, store, sns = aws_services
    topic = sns.subscribe("traveler", "traveler@example.com")
    journey = store.create("traveler", JourneyRequest(origin="Denver", destination="Vail"), topic, int(time.time()) - 100)

    def fail(*_args):
        raise ConnectionError("fixture SNS outage")

    monkeypatch.setattr(sns, "publish", fail)
    monitor = MonitorWorker(store, sns, RouteChecks([80]))
    assert asyncio.run(monitor.run())["journeys_checked"] == 1
    pending = store.list_records("traveler", ALERT, 10)[0]
    assert pending["status"] == "pending"
    assert pending["attempts"] == 1
    assert store.pause("other-user", journey.id) is None
    assert store.pause("traveler", journey.id).active is False
    store.client.update_item(
        TableName=store.table, Key=encode({"pk": pending["pk"], "sk": pending["sk"]}),
        UpdateExpression="SET queue_at = :now", ExpressionAttributeValues=encode({":now": int(time.time()) - 1}),
    )
    assert asyncio.run(monitor.run())["alerts_processed"] == 1
    assert store.list_records("traveler", ALERT, 10)[0]["status"] == "cancelled"


def test_s3_dataset_upload_and_verified_model_resolution(aws_services, tmp_path):
    session, _, _ = aws_services
    client = session.client("s3")
    bucket = "fogguard-artifacts-fixture"
    client.create_bucket(Bucket=bucket)
    client.put_bucket_versioning(Bucket=bucket, VersioningConfiguration={"Status": "Enabled"})
    model = tmp_path / "model.joblib"
    dataset = tmp_path / "data.csv.gz"
    manifest = tmp_path / "manifest.json"
    model.write_bytes(b"unit test payload; not a serialized estimator")
    dataset.write_bytes(b"fixture dataset")
    hash_value = hashlib.sha256(dataset.read_bytes()).hexdigest()
    manifest.write_text(json.dumps({"prepared_sha256": hash_value}))
    result = upload(client, bucket, model, dataset, manifest)
    assert result["dataset_uri"].endswith(f"/datasets/{hash_value}/fog_observations.csv.gz")
    assert client.get_object(Bucket=bucket, Key=result["dataset_uri"].split("/", 3)[-1])["Body"].read() == dataset.read_bytes()
    downloaded = S3ModelArtifact(
        client, bucket, result["FOGGUARD_MODEL_KEY"], result["FOGGUARD_MODEL_SHA256"],
        result["FOGGUARD_MODEL_VERSION_ID"], directory=tmp_path / "cache",
    )
    assert downloaded.resolve().read_bytes() == model.read_bytes()
    invalid = S3ModelArtifact(client, bucket, result["FOGGUARD_MODEL_KEY"], "f" * 64, directory=tmp_path / "cache")
    with pytest.raises(ValueError, match="does not match"):
        invalid.resolve()


def token_factory(monkeypatch):
    issuer = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_fixture"
    auth = CognitoAuth(issuer, "app-client")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(auth.keys, "get_signing_key_from_jwt", lambda _token: SimpleNamespace(key=key.public_key()))

    def sign(subject="traveler", token_use="access", **overrides):
        audience = {"client_id": "app-client"} if token_use == "access" else {
            "aud": "app-client", "email": "traveler@example.com", "email_verified": True,
        }
        payload = {
            "iss": issuer, "sub": subject, "token_use": token_use, "exp": int(time.time()) + 600,
            **audience, **overrides,
        }
        return jwt.encode(payload, key, algorithm="RS256")

    return auth, sign


def test_cognito_authorizes_only_the_jwt_subject(aws_services, monkeypatch):
    session, store, sns = aws_services
    auth, sign = token_factory(monkeypatch)
    access = {"Authorization": "Bearer " + sign()}
    wrong_user = {"Authorization": "Bearer " + sign(subject="different-user")}
    wrong_client = {"Authorization": "Bearer " + sign(client_id="app-other")}
    expired = {"Authorization": "Bearer " + sign(exp=int(time.time()) - 1)}
    id_as_bearer = {"Authorization": "Bearer " + sign(token_use="id")}
    journey = store.create("traveler", JourneyRequest(origin="Denver", destination="Vail", email_notifications=False), None, int(time.time()))

    with TestClient(app) as client:
        app.state.cloud = Cloud(session, auth, store, sns)
        for invalid in ({}, wrong_client, expired, id_as_bearer):
            assert client.get("/api/monitoring/journeys", headers=invalid).status_code == 401
        assert client.get("/api/monitoring/journeys", headers=access).json()[0]["id"] == journey.id
        assert client.get("/api/monitoring/journeys", headers=wrong_user).json() == []
        assert client.post(f"/api/monitoring/journeys/{journey.id}/pause", headers=wrong_user).status_code == 404
        assert client.post(f"/api/monitoring/journeys/{journey.id}/pause", headers=access).json()["active"] is False
    assert auth.verified_email(Principal("traveler"), sign(token_use="id")) == "traveler@example.com"
    with pytest.raises(HTTPException) as wrong_subject:
        auth.verified_email(Principal("traveler"), sign(subject="bad-user", token_use="id"))
    assert wrong_subject.value.status_code == 403


def test_subscription_requires_verified_owner_before_sns_creation(aws_services, monkeypatch):
    session, store, sns = aws_services
    auth, sign = token_factory(monkeypatch)
    accepted = {"Authorization": "Bearer " + sign(), "X-FogGuard-Identity": sign(token_use="id")}
    other_identity = {**accepted, "X-FogGuard-Identity": sign(token_use="id", subject="other-user")}
    unverified = {**accepted, "X-FogGuard-Identity": sign(token_use="id", email_verified=False)}
    with TestClient(app) as client:
        app.state.cloud = Cloud(session, auth, store, sns)
        app.state.routing = SimpleNamespace(get=AsyncMock())
        for headers in (other_identity, unverified):
            response = client.post("/api/monitoring/journeys", headers=headers, json={"origin": "Denver", "destination": "Vail"})
            assert response.status_code == 403
        assert app.state.routing.get.await_count == 0
        response = client.post("/api/monitoring/journeys", headers=accepted, json={"origin": "Denver", "destination": "Vail"})
        assert response.status_code == 201
        assert response.json()["email_notifications"]
        assert response.json()["next_check_at"]
        assert app.state.routing.get.await_count == 1
    assert len(store.list_records("traveler", JOURNEY, 10)) == 1
    assert len(session.client("sns").list_topics()["Topics"]) == 1


class CloudFormationLoader(yaml.SafeLoader):
    pass


def parse_cf(loader, tag, node):
    value = (
        loader.construct_scalar(node) if isinstance(node, yaml.ScalarNode) else
        loader.construct_sequence(node) if isinstance(node, yaml.SequenceNode) else loader.construct_mapping(node)
    )
    return {tag: value}


CloudFormationLoader.add_multi_constructor("!", parse_cf)


def test_scheduler_contract_and_lambda_invocation(aws_services, monkeypatch):
    session, store, sns = aws_services
    template = yaml.load((Path(__file__).resolve().parents[1] / "aws" / "template.yaml").read_text(), Loader=CloudFormationLoader)
    resources = template["Resources"]
    schedule = resources["MonitorSchedule"]["Properties"]
    assert schedule["State"] == "DISABLED"
    assert schedule["Target"]["Arn"] == {"GetAtt": "RouteMonitor.Arn"}
    assert resources["RouteMonitor"]["Type"] == "AWS::Serverless::Function"
    assert resources["MonitorLogs"]["Type"] == "AWS::Logs::LogGroup"
    assert resources["SchedulerRole"]["Properties"]["Policies"][0]["PolicyDocument"]["Statement"][0]["Action"] == "lambda:InvokeFunction"

    scheduler = session.client("scheduler")
    with Stubber(scheduler) as stub:
        request = {
            "Name": "fogguard-monitor", "ScheduleExpression": schedule["ScheduleExpression"],
            "State": schedule["State"],
            "FlexibleTimeWindow": schedule["FlexibleTimeWindow"],
            "Target": {
                "Arn": "arn:aws:lambda:us-east-1:123456789012:function:fogguard-monitor",
                "RoleArn": "arn:aws:iam::123456789012:role/fogguard-scheduler", "Input": "{}",
            },
        }
        stub.add_response("create_schedule", {
            "ScheduleArn": "arn:aws:scheduler:us-east-1:123456789012:schedule/default/fogguard-monitor",
        }, request)
        scheduler.create_schedule(**request)
        stub.assert_no_pending_responses()

    store.create("traveler", JourneyRequest(origin="Denver", destination="Vail", email_notifications=False), None, int(time.time()) - 100)
    monkeypatch.setattr(worker, "dependencies", lambda: (None, Cloud(session, None, store, sns), None))
    monkeypatch.setattr(worker, "build_runtime", lambda *_args: SimpleNamespace(route_analysis=RouteChecks([60])))
    assert worker.handler({"untrusted_owner": "attacker"}, None)["journeys_checked"] == 1
    assert store.list_records("traveler", ALERT, 10)[0]["status"] == "in_app"

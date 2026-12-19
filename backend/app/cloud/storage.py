from datetime import datetime, timezone
from uuid import uuid4

from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from botocore.exceptions import ClientError

from .contracts import JourneyRequest, JourneyView, NotificationView


SERIALIZER = TypeSerializer()
DESERIALIZER = TypeDeserializer()
JOURNEY = "JOURNEY"
ALERT = "ALERT"
INDEX = "DueIndex"
LEASE_SECONDS = 300


def encode(values: dict) -> dict:
    return {key: SERIALIZER.serialize(value) for key, value in values.items()}


def decode(values: dict) -> dict:
    return {key: DESERIALIZER.deserialize(value) for key, value in values.items()}


def utc(timestamp):
    return datetime.fromtimestamp(int(timestamp), timezone.utc)


def owner_key(owner: str) -> str:
    return "USER#" + owner


def journey_view(item: dict) -> JourneyView:
    return JourneyView(
        **{key: item[key] for key in (
            "id", "origin", "destination", "active", "threshold", "escalation_delta", "interval_minutes",
            "email_notifications",
        )},
        next_check_at=utc(item["queue_at"]) if item["active"] else None,
        latest=item.get("latest"),
    )


def notification_view(item: dict) -> NotificationView:
    return NotificationView(
        **{key: item.get(key) for key in (
            "id", "journey_id", "route", "status", "reason", "score", "previous_score", "quality", "highest_segment",
        )},
        created_at=utc(item["created_at"]),
    )


class MonitorStore:
    def __init__(self, client, table: str):
        self.client = client
        self.table = table

    def create(self, owner: str, journey: JourneyRequest, topic: str | None, now: int) -> JourneyView:
        identifier = str(uuid4())
        item = {
            "pk": owner_key(owner), "sk": f"{JOURNEY}#{identifier}", "id": identifier,
            **journey.model_dump(), "active": True, "topic_arn": topic,
            "queue_kind": JOURNEY, "queue_at": now, "created_at": now,
        }
        self.client.put_item(TableName=self.table, Item=encode(item), ConditionExpression="attribute_not_exists(pk)")
        return journey_view(item)

    def get_journey(self, pk: str, identifier: str) -> dict | None:
        result = self.client.get_item(
            TableName=self.table, Key=encode({"pk": pk, "sk": f"{JOURNEY}#{identifier}"}), ConsistentRead=True,
        )
        return decode(result["Item"]) if "Item" in result else None

    def list_records(self, owner: str, kind: str, limit: int) -> list[dict]:
        result = self.client.query(
            TableName=self.table, KeyConditionExpression="pk = :pk AND begins_with(sk, :prefix)",
            ExpressionAttributeValues=encode({":pk": owner_key(owner), ":prefix": kind + "#"}),
            Limit=limit, ScanIndexForward=False, ConsistentRead=True,
        )
        return [decode(item) for item in result["Items"]]

    def pause(self, owner: str, identifier: str) -> JourneyView | None:
        try:
            result = self.client.update_item(
                TableName=self.table, Key=encode({"pk": owner_key(owner), "sk": f"{JOURNEY}#{identifier}"}),
                ConditionExpression="attribute_exists(pk)",
                UpdateExpression="SET active = :active REMOVE queue_kind, queue_at, lease, lease_until",
                ExpressionAttributeValues=encode({":active": False}), ReturnValues="ALL_NEW",
            )
            return journey_view(decode(result["Attributes"]))
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return None
            raise

    def due(self, kind: str, now: int, limit: int) -> list[dict]:
        result = self.client.query(
            TableName=self.table, IndexName=INDEX, KeyConditionExpression="queue_kind = :kind AND queue_at <= :now",
            ExpressionAttributeValues=encode({":kind": kind, ":now": now}), Limit=limit,
        )
        return [decode(item) for item in result["Items"]]

    def claim(self, item: dict, kind: str, now: int) -> dict | None:
        try:
            result = self.client.update_item(
                TableName=self.table, Key=encode({"pk": item["pk"], "sk": item["sk"]}),
                ConditionExpression="queue_kind = :kind AND queue_at <= :now AND (attribute_not_exists(lease_until) OR lease_until <= :now)",
                UpdateExpression="SET lease = :lease, lease_until = :until",
                ExpressionAttributeValues=encode({
                    ":kind": kind, ":now": now, ":lease": str(uuid4()), ":until": now + LEASE_SECONDS,
                }), ReturnValues="ALL_NEW",
            )
            return decode(result["Attributes"])
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return None
            raise

    def commit_check(self, claimed: dict, latest: dict, now: int, alert: dict | None):
        item = {key: value for key, value in claimed.items() if key not in {"lease", "lease_until"}}
        item["latest"] = latest
        item["queue_at"] = now + int(item["interval_minutes"]) * 60
        if latest["score"] is not None:
            item["previous_score"] = latest["score"]

        operations = [{"Put": {
            "TableName": self.table, "Item": encode(item),
            "ConditionExpression": "lease = :lease AND queue_kind = :kind",
            "ExpressionAttributeValues": encode({":lease": claimed["lease"], ":kind": JOURNEY}),
        }}]
        if alert:
            operations.append({"Put": {
                "TableName": self.table, "Item": encode(alert), "ConditionExpression": "attribute_not_exists(pk)",
            }})
        self.client.transact_write_items(TransactItems=operations)

    def finish_alert(self, claimed: dict, status: str, now: int, message_id: str | None = None):
        item = {key: value for key, value in claimed.items() if key not in {"lease", "lease_until", "queue_at", "queue_kind"}}
        item["status"] = status
        item["attempts"] = int(claimed.get("attempts", 0)) + 1
        if status == "pending":
            item.update(queue_kind=ALERT, queue_at=now + min(3600, 60 * 2 ** item["attempts"]))
        if message_id:
            item["sns_message_id"] = message_id
        self.client.put_item(
            TableName=self.table, Item=encode(item), ConditionExpression="lease = :lease",
            ExpressionAttributeValues=encode({":lease": claimed["lease"]}),
        )

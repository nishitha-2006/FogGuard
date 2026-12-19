import hashlib


class SnsNotifications:
    def __init__(self, client, prefix: str):
        self.client = client
        self.prefix = prefix

    def owner_prefix(self, owner: str) -> str:
        owner_hash = hashlib.sha256(owner.encode()).hexdigest()[:32]
        return f"{self.prefix}-{owner_hash}-"

    def subscribe(self, owner: str, email: str) -> str:
        address_hash = hashlib.sha256(email.strip().casefold().encode()).hexdigest()[:20]
        name = self.owner_prefix(owner) + address_hash
        arn = self.client.create_topic(Name=name)["TopicArn"]
        paginator = self.client.get_paginator("list_subscriptions_by_topic")
        for page in paginator.paginate(TopicArn=arn):
            if any(item["Protocol"] == "email" and item["Endpoint"] == email for item in page["Subscriptions"]):
                return arn
        self.client.subscribe(TopicArn=arn, Protocol="email", Endpoint=email, ReturnSubscriptionArn=True)
        return arn

    def publish(self, owner: str, topic: str, alert: dict) -> str:
        if not topic.rsplit(":", 1)[-1].startswith(self.owner_prefix(owner)):
            raise ValueError("SNS destination does not belong to this account.")
        qualifier = "at least " if alert["quality"] == "partial" else ""
        previous = alert.get("previous_score")
        comparison = f" Previous covered score: {previous}/100." if previous is not None else ""
        segment = alert.get("highest_segment")
        location = f" Highest scored segment: {segment}." if segment else ""
        result = self.client.publish(
            TopicArn=topic, Subject="FogGuard route risk threshold",
            Message=(
                f"{alert['route']} · Forecast risk {qualifier}{alert['score']}/100."
                f"{comparison}{location} {alert['reason']}\n"
                "Scores reflect forecast hazards at sampled road segments. Check official travel conditions.\n"
                f"Alert ID: {alert['id']}"
            ),
            MessageAttributes={"alert_id": {"DataType": "String", "StringValue": alert["id"]}},
        )
        return result["MessageId"]

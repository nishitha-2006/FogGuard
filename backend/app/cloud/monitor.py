import logging
import time
from datetime import datetime, timezone

from starlette.concurrency import run_in_threadpool

from ..route_intelligence import AnalysisRequest
from .contracts import MonitorSnapshot
from .storage import ALERT, JOURNEY

LOG = logging.getLogger(__name__)


def alert_for_check(journey: dict, snapshot: MonitorSnapshot, now: int) -> dict | None:
    score = snapshot.score
    previous = journey.get("previous_score")
    threshold = int(journey["threshold"])
    if score is None or score < threshold:
        return None
    reason = None
    if previous is None:
        reason = "The first scored check met the configured threshold."
    elif previous < threshold:
        reason = "The forecast risk crossed the configured threshold."
    elif score - previous >= int(journey["escalation_delta"]):
        reason = "The forecast risk increased by the configured escalation amount."
    if reason is None:
        return None
    identifier = f"{int(journey['queue_at']):012d}-{journey['id']}"
    alert = {
        "pk": journey["pk"], "sk": f"{ALERT}#{identifier}", "id": identifier,
        "journey_id": journey["id"], "route": f"{journey['origin']} → {journey['destination']}",
        "created_at": now, "score": score, "previous_score": previous, "reason": reason,
        "quality": snapshot.quality, "highest_segment": snapshot.highest_segment,
        "status": "pending" if journey.get("topic_arn") else "in_app",
    }
    if journey.get("topic_arn"):
        alert.update(queue_kind=ALERT, queue_at=now)
    return alert


class MonitorWorker:
    def __init__(self, store, notifier, route_analysis):
        self.store = store
        self.notifier = notifier
        self.route_analysis = route_analysis

    async def run(self, limit=8, can_continue=lambda: True) -> dict:
        now = int(time.time())
        summary = {"journeys_checked": 0, "alerts_processed": 0, "errors": 0}
        for kind in (ALERT, JOURNEY):
            due = await run_in_threadpool(self.store.due, kind, now, limit)
            for item in due:
                if not can_continue():
                    LOG.info("route_monitor_budget_reached")
                    return summary
                try:
                    if kind == ALERT:
                        summary["alerts_processed"] += int(await self.deliver(item))
                    else:
                        summary["journeys_checked"] += int(await self.check(item))
                except Exception as exc:
                    # Do not log route names, addresses, tokens, or provider response bodies.
                    LOG.warning("route_monitor_record_failed kind=%s error=%s", kind, type(exc).__name__)
                    summary["errors"] += 1
        LOG.info("route_monitor_complete checks=%s alerts=%s errors=%s", *summary.values())
        return summary

    async def check(self, item: dict) -> bool:
        claimed = await run_in_threadpool(self.store.claim, item, JOURNEY, int(time.time()))
        if claimed is None:
            return False
        try:
            result = await self.route_analysis.analyze(AnalysisRequest(
                origin=claimed["origin"], destination=claimed["destination"], offsets_hours=[0],
            ))
            route = result.routes[0]
            window = route.departures[0]
            evidence = next((row for row in window.segments if row.segment_id == window.highest_risk_segment), None)
            snapshot = MonitorSnapshot(
                checked_at=result.evaluated_at, score=window.score, category=window.category,
                quality=window.data_quality, highest_segment=window.highest_risk_segment,
                weather_source=evidence.weather_source if evidence else None,
                forecast_valid_at=evidence.forecast.valid_at if evidence and evidence.forecast else None,
                model_version=evidence.model_version if evidence else None,
                explanation=window.explanation,
            )
        except Exception as exc:
            LOG.warning("route_monitor_analysis_unavailable error=%s", type(exc).__name__)
            snapshot = MonitorSnapshot(
                checked_at=datetime.now(timezone.utc), score=None, category="unrated", quality="insufficient",
                explanation="Route or forecast services were unavailable during this check.",
            )
        now = int(time.time())
        alert = alert_for_check(claimed, snapshot, now)
        await run_in_threadpool(self.store.commit_check, claimed, snapshot.model_dump(mode="json"), now, alert)
        if alert and alert["status"] == "pending":
            await self.deliver(alert)
        return True

    async def deliver(self, item: dict) -> bool:
        now = int(time.time())
        claimed = await run_in_threadpool(self.store.claim, item, ALERT, now)
        if claimed is None:
            return False
        journey = await run_in_threadpool(self.store.get_journey, claimed["pk"], claimed["journey_id"])
        if not journey or not journey["active"] or not journey.get("topic_arn"):
            await run_in_threadpool(self.store.finish_alert, claimed, "cancelled", now)
            return True
        try:
            identifier = await run_in_threadpool(
                self.notifier.publish, claimed["pk"].removeprefix("USER#"), journey["topic_arn"], claimed,
            )
        except Exception as exc:
            LOG.warning("route_monitor_sns_failed error=%s", type(exc).__name__)
            status = "failed" if int(claimed.get("attempts", 0)) >= 5 else "pending"
            await run_in_threadpool(self.store.finish_alert, claimed, status, now)
        else:
            await run_in_threadpool(self.store.finish_alert, claimed, "published", now, identifier)
        return True

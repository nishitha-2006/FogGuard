import time
from typing import Annotated
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from ..cloud.agent import TravelAgent
from ..cloud.auth import Principal
from ..cloud.contracts import AgentRequest, AgentResult, JourneyRequest, JourneyView, NotificationView
from ..cloud.storage import ALERT, JOURNEY, journey_view, notification_view
from ..services.errors import ServiceUnavailable

router = APIRouter(tags=["Travel agent and monitoring"])


def principal(request: Request) -> Principal:
    auth = request.app.state.cloud.auth
    if auth is None:
        raise ServiceUnavailable("identity_unavailable", "Cognito sign-in is not configured.")
    return auth.authenticate(request.headers.get("Authorization"))


User = Annotated[Principal, Depends(principal)]


def monitoring(request: Request):
    cloud = request.app.state.cloud
    if cloud.store is None:
        raise ServiceUnavailable("monitoring_unavailable", "Route monitoring storage is not configured.")
    return cloud


@router.get("/assistant/status")
def status(request: Request):
    cloud = request.app.state.cloud
    return {
        "agent_configured": bool(request.app.state.bedrock_model_id and cloud.auth),
        "monitoring_configured": bool(cloud.store and cloud.auth),
        "sns_configured": bool(cloud.notifier),
    }


@router.post("/assistant/chat", response_model=AgentResult, responses={501: {"description": "Bedrock integration not configured"}})
async def chat(payload: AgentRequest, request: Request):
    model_id = getattr(request.app.state, 'bedrock_model_id', None)
    if not model_id:
        raise HTTPException(501, "The AI assistant is unavailable until Amazon Bedrock is configured.")
    user = await run_in_threadpool(principal, request)
    cloud = request.app.state.cloud
    agent = TravelAgent(model_id, cloud.session, request.app.state.runtime, cloud.store)
    return await agent.reply(user.sub, payload)


@router.get("/monitoring/journeys", response_model=list[JourneyView])
def list_journeys(request: Request, user: User, limit: Annotated[int, Query(ge=1, le=100)] = 50):
    try:
        return [journey_view(row) for row in monitoring(request).store.list_records(user.sub, JOURNEY, limit)]
    except (BotoCoreError, ClientError) as exc:
        raise ServiceUnavailable("monitoring_unavailable", "Saved journeys are temporarily unavailable.") from exc


@router.post("/monitoring/journeys", response_model=JourneyView, status_code=201)
async def create_journey(payload: JourneyRequest, request: Request, user: User):
    cloud = monitoring(request)
    topic = None
    email = None
    if payload.email_notifications:
        if cloud.notifier is None:
            raise ServiceUnavailable("sns_unavailable", "SNS email alerts are not configured.")
        email = await run_in_threadpool(
            cloud.auth.verified_email, user, request.headers.get("X-FogGuard-Identity")
        )
    await request.app.state.routing.get(payload)
    try:
        if email:
            topic = await run_in_threadpool(cloud.notifier.subscribe, user.sub, email)
        return await run_in_threadpool(cloud.store.create, user.sub, payload, topic, int(time.time()))
    except (BotoCoreError, ClientError) as exc:
        raise ServiceUnavailable("monitoring_unavailable", "The monitoring subscription could not be saved.") from exc


@router.post("/monitoring/journeys/{journey_id}/pause", response_model=JourneyView)
def pause_journey(journey_id: UUID, request: Request, user: User):
    try:
        result = monitoring(request).store.pause(user.sub, str(journey_id))
    except (BotoCoreError, ClientError) as exc:
        raise ServiceUnavailable("monitoring_unavailable", "The monitoring subscription could not be paused.") from exc
    if result is None:
        raise HTTPException(404, "Journey not found.")
    return result


@router.get("/monitoring/alerts", response_model=list[NotificationView])
def list_alerts(request: Request, user: User, limit: Annotated[int, Query(ge=1, le=100)] = 30):
    try:
        return [notification_view(row) for row in monitoring(request).store.list_records(user.sub, ALERT, limit)]
    except (BotoCoreError, ClientError) as exc:
        raise ServiceUnavailable("monitoring_unavailable", "Alert history is temporarily unavailable.") from exc

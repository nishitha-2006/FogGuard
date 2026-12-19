"""Scheduled Lambda entry point. Event payloads never select a tenant or recipient."""

import asyncio
import logging
from functools import lru_cache

import httpx

from backend.app.cloud.monitor import MonitorWorker
from backend.app.cloud.runtime import build_cloud, build_prediction, build_runtime
from backend.app.config import get_settings


@lru_cache
def dependencies():
    settings = get_settings()
    cloud = build_cloud(settings)
    if cloud.store is None or cloud.notifier is None:
        raise RuntimeError("The monitoring table and SNS topic prefix are required.")
    return settings, cloud, build_prediction(settings, cloud)


async def process(context):
    settings, cloud, prediction = dependencies()
    async with httpx.AsyncClient(timeout=httpx.Timeout(8, connect=4)) as client:
        runtime = build_runtime(settings, client, prediction)
        worker = MonitorWorker(cloud.store, cloud.notifier, runtime.route_analysis)
        return await worker.run(can_continue=lambda: context is None or context.get_remaining_time_in_millis() > 35000)


def handler(_event, context):
    logging.getLogger("backend.app.cloud.monitor").setLevel(logging.INFO)
    return asyncio.run(process(context))

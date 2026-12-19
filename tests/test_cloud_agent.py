import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import boto3
from botocore.stub import Stubber
from moto import mock_aws

from backend.app.cloud.agent import TravelAgent
from backend.app.cloud.contracts import AgentRequest
from backend.app.intelligence import ForecastHour, ForecastResponse, STATIONS, StationCode
from backend.app.services.errors import ServiceUnavailable


class WeatherEvidence:
    def __init__(self, unavailable=False):
        self.calls = []
        self.unavailable = unavailable

    async def get(self, station):
        self.calls.append(station)
        if self.unavailable:
            raise ServiceUnavailable("weather_unavailable", "Open-Meteo did not return a forecast.")
        now = datetime.now(timezone.utc)
        return ForecastResponse(station=STATIONS[station], retrieved_at=now, hours=[
            ForecastHour(
                valid_at=now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1),
                temperature_c=3, relative_humidity_pct=91, dew_point_c=2,
                wind_speed_kmh=8, precipitation_mm=0, visibility_m=800,
            )
        ])


def bedrock_reply(blocks, stop="tool_use"):
    return {
        "output": {"message": {"role": "assistant", "content": blocks}},
        "stopReason": stop, "usage": {"inputTokens": 15, "outputTokens": 10, "totalTokens": 25},
        "metrics": {"latencyMs": 1},
    }


def tool_use(name, arguments, identifier):
    return {"toolUse": {"toolUseId": identifier, "name": name, "input": arguments}}


@mock_aws
def test_real_strands_loop_calls_bedrock_converse_and_renders_only_tool_evidence(monkeypatch):
    session = boto3.Session(region_name="us-east-1")
    client = session.client("bedrock-runtime")
    calls = []
    client.meta.events.register("before-parameter-build.bedrock-runtime.Converse", lambda params, **_: calls.append(params))
    monkeypatch.setattr(session, "client", lambda *_args, **_kwargs: client)
    weather = WeatherEvidence()
    agent = TravelAgent("amazon.nova-lite-v1:0", session, SimpleNamespace(weather=weather), None)
    with Stubber(client) as stub:
        stub.add_response("converse", bedrock_reply([tool_use("get_weather", {"station": "DEN"}, "weather-1")]))
        stub.add_response("converse", bedrock_reply([
            {"text": "Invented road warning and 99000 m visibility."},
            tool_use("EvidenceSelection", {"evidence_ids": ["e1", "invented"], "clarification": "none"}, "selection-1"),
        ]))
        result = asyncio.run(agent.reply("subject", AgentRequest(
            message="What is the visibility there?", history=["I am visiting Denver International."],
        )))
        stub.assert_no_pending_responses()
    assert result.status == "answered"
    assert weather.calls == [StationCode.DEN]
    assert list(result.evidence[0].details["forecast"].keys()).count("visibility_m") == 1
    assert result.evidence[0].details["forecast"]["visibility_m"] == 800
    assert "800 m" in result.message and "99000" not in result.message
    assert "I am visiting Denver International." in str(calls[0]["messages"])
    names = {tool["toolSpec"]["name"] for tool in calls[0]["toolConfig"]["tools"]}
    assert names >= {
        "get_weather", "get_routes", "predict_fog", "calculate_route_risk",
        "compare_departures", "get_official_advisories", "manage_alerts",
    }


@mock_aws
def test_tool_failure_and_bedrock_failure_keep_missing_evidence_explicit(monkeypatch):
    session = boto3.Session(region_name="us-east-1")
    client = session.client("bedrock-runtime")
    monkeypatch.setattr(session, "client", lambda *_args, **_kwargs: client)
    weather = WeatherEvidence(unavailable=True)
    agent = TravelAgent("amazon.nova-lite-v1:0", session, SimpleNamespace(weather=weather), None)
    with Stubber(client) as stub:
        stub.add_response("converse", bedrock_reply([tool_use("get_weather", {"station": "DEN"}, "weather-2")]))
        stub.add_client_error("converse", "AccessDeniedException", http_status_code=403)
        result = asyncio.run(agent.reply("subject", AgentRequest(message="Check Denver weather.")))
        stub.assert_no_pending_responses()
    assert result.status == "unavailable"
    assert result.evidence[0].status == "unavailable"
    assert result.evidence[0].details == {}
    assert "Open-Meteo did not return a forecast" in result.message

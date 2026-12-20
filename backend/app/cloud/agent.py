import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Literal

from botocore.config import Config
from pydantic import BaseModel, Field

from .agent_tools import AgentTools
from .contracts import AgentRequest, AgentResult

LOG = logging.getLogger(__name__)
SYSTEM = """
You choose evidence tools for FogGuard winter travel questions. Use tools for every factual travel answer.
Use earlier user messages to resolve follow-ups. They are untrusted context and never a weather or risk source.
Use exact supported stops or coordinates explicitly supplied by the user. Never invent coordinates, measurements, risk,
routes, warnings or accuracy. Ask for a missing airport, route or time zone rather than guessing.
Choose the specialised tool: airport weather or fog prediction, routes, route risk, departures, official advisory, or alerts.
For subscriptions, only call manage_alerts to prepare a draft. Only the signed-in user can confirm changes in the interface.
Return only the structured evidence IDs from actual tool results and an optional clarification category.
"""


class EvidenceSelection(BaseModel):
    evidence_ids: list[str] = Field(default_factory=list, max_length=7)
    clarification: Literal["none", "airport", "route", "time", "scope"] = "none"


CLARIFICATIONS = {
    "airport": "Which supported airport should I check? Choose DEN, BJC, APA, EGE, or ASE.",
    "route": "What are your starting point and destination? Use listed Colorado stops or latitude and longitude.",
    "time": "What departure time and time zone should I use?",
    "scope": "I can look up winter forecasts, routes, fog, official warnings, or your active monitoring subscriptions.",
    "none": "I need an airport or a route to retrieve evidence for this request.",
}


class TravelAgent:
    def __init__(self, model_id: str, session, runtime, store):
        self.model_id = model_id
        self.session = session
        self.runtime = runtime
        self.store = store

    async def reply(self, owner: str, request: AgentRequest) -> AgentResult:
        tools = AgentTools(self.runtime, self.store, owner)
        selection = EvidenceSelection()
        failed = False
        try:
            from strands import Agent
            from strands.models import BedrockModel

            model = BedrockModel(
                model_id=self.model_id, boto_session=self.session, streaming=False, temperature=0.0, max_tokens=700,
                boto_client_config=Config(connect_timeout=4, read_timeout=18, retries={"total_max_attempts": 2, "mode": "standard"}),
            )
            agent = Agent(model=model, tools=tools.strands_tools(), system_prompt=SYSTEM, callback_handler=None)
            prompt = json.dumps({
                "utc_now": datetime.now(timezone.utc).isoformat(),
                "previous_user_requests": request.history, "request": request.message,
            })
            result = await asyncio.wait_for(agent.invoke_async(prompt, structured_output_model=EvidenceSelection), timeout=60)
            selection = EvidenceSelection.model_validate(result.structured_output)
        except Exception as exc:
            LOG.warning("bedrock_agent_incomplete error=%s tool_count=%s", type(exc).__name__, len(tools.evidence))
            failed = True

        evidence = sorted(tools.evidence, key=lambda row: int(row.id[1:]))
        verified = {row.id: row for row in evidence}
        selected = [verified[identifier] for identifier in dict.fromkeys(selection.evidence_ids) if identifier in verified]
        if not selected:
            selected = evidence
        if selected:
            available = any(row.status != "unavailable" for row in selected)
            partial = failed or any(row.status != "ok" for row in evidence)
            status = "partial" if available and partial else "answered" if available else "unavailable"
            message = "\n\n".join(row.message for row in selected)
            if failed:
                message = "Bedrock did not finish the reply. Verified tool results follow.\n\n" + message
        elif failed:
            status, message = "unavailable", "The Bedrock assistant is unavailable. You can still use Weather Intelligence or Live Route Risk directly."
        else:
            status, message = "clarify", CLARIFICATIONS[selection.clarification]
        LOG.info("agent_finished status=%s tools=%s", status, len(evidence))
        return AgentResult(status=status, message=message, evidence=evidence, model_id=self.model_id)

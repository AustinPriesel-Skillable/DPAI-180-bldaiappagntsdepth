"""
SkyAssist - Contoso Air travel assistant (lab app for "AI FinOps for agents").

A small FastAPI service that runs on Azure Container Apps and calls two Microsoft
Foundry prompt agents:

    flight-advisor   - fares, schedules, changes and upgrades
    baggage-policy   - baggage allowance and fees

Every /chat response returns the agent used, the model that answered and the token
usage, so the lab's load test can calculate unit economics.

FinOps behaviour built in:
  * If a Foundry cost control blocks an agent (HTTP 429 with the header
    x-ms-budget-cause: budget_exceeded), the app does NOT retry. It returns a polite
    fallback answer with "budget_blocked": true, so customers still get a response.
  * MAX_OUTPUT_TOKENS caps the length of every answer (0 = no cap).
  * LOG_LEVEL=DEBUG writes full prompts and answers to the console. Container Apps
    sends console logs to Log Analytics, where ingestion is billed per GB.

Environment variables
    PROJECT_ENDPOINT    Foundry project endpoint
    FLIGHT_AGENT        default: flight-advisor
    BAGGAGE_AGENT       default: baggage-policy
    MAX_OUTPUT_TOKENS   default: 0 (no cap)
    LOG_LEVEL           default: DEBUG
    DRY_RUN             true = fake answers, no Azure calls (for rehearsals)
"""
import json
import logging
import os
import random
import re
import time
import uuid

from fastapi import FastAPI
from pydantic import BaseModel, Field

PROJECT_ENDPOINT = os.getenv("PROJECT_ENDPOINT", "")
FLIGHT_AGENT = os.getenv("FLIGHT_AGENT", "flight-advisor")
BAGGAGE_AGENT = os.getenv("BAGGAGE_AGENT", "baggage-policy")
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "0") or 0)
LOG_LEVEL = os.getenv("LOG_LEVEL", "DEBUG").upper()
DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"

logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("skyassist")

BAGGAGE_WORDS = re.compile(r"\b(bag|bags|baggage|luggage|suitcase|carry-on|carry on|checked|golf|ski|skis|surfboard|pet|pets|dog|cat|kg|overweight|oversize|stroller|strollers)\b", re.I)

FALLBACK = ("SkyAssist is very busy right now. You can manage your booking at contosoair.example/manage "
            "or call us on 1-800-555-0199. Resolution: Handed off to the self-service site.")

app = FastAPI(title="SkyAssist - Contoso Air travel assistant", version="1.0.0")
_clients: dict = {}


class ChatRequest(BaseModel):
    message: str = Field(..., examples=["How much does a second checked bag cost on a domestic flight?"])
    session_id: str | None = None
    channel: str = Field("web", examples=["web", "callcenter"])


class BudgetBlocked(Exception):
    pass


def route(message: str) -> str:
    """Pick the agent. Simple keyword routing - no extra model call needed."""
    return BAGGAGE_AGENT if BAGGAGE_WORDS.search(message) else FLIGHT_AGENT


def get_client(agent: str):
    if agent not in _clients:
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential
        project = AIProjectClient(endpoint=PROJECT_ENDPOINT, credential=DefaultAzureCredential())
        # No automatic retries: a cost-control block must not be retried.
        _clients[agent] = project.get_openai_client(agent_name=agent).with_options(max_retries=0)
    return _clients[agent]


def call_agent(agent: str, message: str):
    if DRY_RUN:
        time.sleep(0.02)
        big = agent == FLIGHT_AGENT
        out = random.randint(250, 450) if big else random.randint(120, 260)
        if MAX_OUTPUT_TOKENS:
            out = min(out, MAX_OUTPUT_TOKENS)
        text = f"(dry run answer from {agent})\nResolution: sample outcome."
        model = os.getenv(f"DRY_MODEL_{agent.replace('-', '_').upper()}", "gpt-5.4")
        return text, model, {"input": random.randint(900, 1100), "cached": 768, "output": out}

    import openai
    client = get_client(agent)
    kwargs = {"input": message}
    if MAX_OUTPUT_TOKENS:
        kwargs["max_output_tokens"] = MAX_OUTPUT_TOKENS
    try:
        r = client.responses.create(**kwargs)
    except openai.APIStatusError as e:
        headers = getattr(e.response, "headers", {}) or {}
        if headers.get("x-ms-budget-cause") == "budget_exceeded" or "Budget exceeded for cost control" in str(e):
            raise BudgetBlocked(str(e)) from e
        raise
    u = r.usage
    cached = getattr(getattr(u, "input_tokens_details", None), "cached_tokens", 0) or 0
    return (r.output_text or "").strip(), r.model, {"input": u.input_tokens, "cached": cached, "output": u.output_tokens}


@app.get("/health")
def health():
    return {"status": "ok", "dry_run": DRY_RUN, "max_output_tokens": MAX_OUTPUT_TOKENS, "log_level": LOG_LEVEL}


@app.post("/chat")
def chat(req: ChatRequest):
    session_id = req.session_id or str(uuid.uuid4())
    agent = route(req.message)
    start = time.time()
    log.debug("PROMPT session=%s channel=%s agent=%s message=%s", session_id, req.channel, agent, req.message)
    try:
        text, model, usage = call_agent(agent, req.message)
        blocked = False
    except BudgetBlocked as e:
        log.warning("BUDGET_BLOCKED session=%s agent=%s detail=%s", session_id, agent, str(e)[:200])
        text, model, usage, blocked = FALLBACK, None, {"input": 0, "cached": 0, "output": 0}, True
    secs = round(time.time() - start, 2)
    resolved = "resolution:" in text.lower()
    log.debug("ANSWER session=%s agent=%s text=%s", session_id, agent, text)
    log.info(json.dumps({"event": "chat", "session": session_id, "channel": req.channel, "agent": agent,
                         "model": model, "usage": usage, "seconds": secs, "resolved": resolved,
                         "budget_blocked": blocked}))
    return {"session_id": session_id, "channel": req.channel, "agent": agent, "model": model,
            "answer": text, "usage": usage, "seconds": secs, "resolved": resolved, "budget_blocked": blocked}

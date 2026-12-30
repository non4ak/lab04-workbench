import os

import httpx
from dotenv import load_dotenv
from google.adk import Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import context, format_check, gate, intake, invalid, publish, reject

load_dotenv()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")


def build_workflow(model: BaseLlm | str) -> Workflow:
    team = build_agents(model)
    reviews = JoinNode(name="reviews")
    return Workflow(name="docker_team", max_concurrency=2, edges=[
        ("START", intake),
        (intake, {"ok": context, "reject": reject}),
        (context, team.writer),
        (team.writer, format_check),
        (format_check, {"ok": (team.runtime, team.safety), "fix": team.writer, "invalid": invalid}),
        (team.runtime, reviews),
        (team.safety, reviews),
        (reviews, team.lead, gate),
        (gate, {"revise": team.writer, "publish": publish}),
    ])


def model_client() -> Gemini:
    options = types.HttpOptions(
        timeout=45000,
        async_client_args={"transport": httpx.AsyncHTTPTransport()},
    )
    return Gemini(
        model=MODEL,
        client_kwargs={"http_options": options},
        retry_options=types.HttpRetryOptions(attempts=3, initial_delay=60, max_delay=65),
    )


root_agent = build_workflow(model_client())
app = App(root_agent=root_agent, name="app")

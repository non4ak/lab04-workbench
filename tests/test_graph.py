import asyncio
import json
from collections.abc import AsyncGenerator

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

from app.agent import build_workflow
from app.nodes import MAX_DRAFTS, format_issues
from run_cli import Run, run_once

REQUEST = "Build a Python 3.12 service running main.py."
GOOD = "FROM python:3.12.8 AS build\nCOPY main.py /srv/\nFROM python:3.12.8-slim\nCOPY --from=build /srv /srv\nUSER 1001\nCMD [\"python\",\"/srv/main.py\"]"
BAD = "FROM python:latest\nUSER root"
FIX = {"decision": "REVISE", "comments": ["Copy main.py"]}
OK = {"decision": "APPROVE", "comments": []}


class ScriptedLlm(BaseLlm):
    drafts: list[str]
    decisions: list[dict[str, object]]
    calls: list[str] = Field(default_factory=list)

    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(llm_request.config.system_instruction)
        role = next(key for key in ["Build author", "Runtime auditor", "Permissions auditor", "Release lead"]
                    if key in instruction)
        index = self.calls.count(role)
        self.calls.append(role)
        answer: dict[str, object]
        if role == "Build author":
            answer = {"dockerfile": self.drafts[index], "checks": ["Run the image"]}
        elif role == "Release lead":
            answer = self.decisions[index]
        else:
            answer = {"issues": []}
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=json.dumps(answer))]))


def execute(request: str, drafts: list[str], decisions: list[dict[str, object]]) -> Run:
    model = ScriptedLlm(model="scripted", drafts=drafts, decisions=decisions)
    run = asyncio.run(run_once(build_workflow(model), request))
    assert run["calls"] == len(model.calls)
    return run


def test_approval() -> None:
    run = execute(REQUEST, [GOOD], [OK])
    assert run["calls"] == 4 and run["state"]["stop"] == "approved"
    assert "USER 1001" in str(run["state"]["report"])


def test_revision() -> None:
    run = execute(REQUEST, [GOOD, GOOD], [FIX, OK])
    assert run["calls"] == 8 and run["state"]["feedback"] == "Copy main.py"
    assert run["state"]["stop"] == "approved"


def test_limit() -> None:
    run = execute(REQUEST, [GOOD] * MAX_DRAFTS, [FIX] * MAX_DRAFTS)
    assert run["calls"] == 4 * MAX_DRAFTS and run["state"]["stop"] == "limit"


def test_format_repair() -> None:
    run = execute(REQUEST, [BAD, GOOD], [OK])
    assert run["calls"] == 5 and run["state"]["drafts"] == 2


def test_invalid_limit() -> None:
    run = execute(REQUEST, [BAD] * MAX_DRAFTS, [])
    assert run["calls"] == MAX_DRAFTS and run["state"]["stop"] == "invalid"
    assert "result" not in run["state"]


@pytest.mark.parametrize("request_text", ["hi", "x" * 2001])
def test_rejection(request_text: str) -> None:
    run = execute(request_text, [], [])
    assert run["calls"] == 0 and run["state"]["stop"] == "rejected"


@pytest.mark.parametrize("text", [GOOD+"\nUSER 0:0", GOOD+"\nUSER root", GOOD.replace("3.12.8","latest"),
                                  GOOD.split("FROM python:3.12.8-slim")[0]+"USER 1001"])
def test_rules(text: str) -> None:
    assert format_issues(text)
    assert not format_issues(GOOD)

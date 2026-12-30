import argparse
import asyncio
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

from google.adk.agents import BaseAgent
from google.adk.runners import InMemoryRunner
from google.genai import types

from app.agent import MODEL, model_client, root_agent
from app.agents import build_solo
from app.nodes import render
from app.schemas import Result


class Step(TypedDict):
    t: float
    author: str
    node: str
    route: str | None
    text: str
    tokens: int


class Run(TypedDict):
    model: str
    request: str
    state: dict[str, object]
    trace: list[Step]
    calls: int
    tokens: int
    seconds: float


async def run_once(agent: BaseAgent, request: str, progress: Callable[[str], None] = print) -> Run:
    runner = InMemoryRunner(agent=agent, app_name="app")
    session = await runner.session_service.create_session(app_name="app", user_id="student")
    message = types.Content(role="user", parts=[types.Part(text=request)])
    trace: list[Step] = []
    start = time.perf_counter()
    async for event in runner.run_async(user_id="student", session_id=session.id, new_message=message):
        if event.error_code:
            raise RuntimeError(f"{event.author}: {event.error_code} {event.error_message}")
        text = "".join(p.text or "" for p in event.content.parts or []) if event.content else ""
        if event.node_info or text:
            progress(event.node_info.path if event.node_info else event.author)
        trace.append(Step(t=round(time.perf_counter()-start, 3), author=event.author,
                          node=event.node_info.path if event.node_info else "",
                          route=event.actions.route, text=text,
                          tokens=event.usage_metadata.total_token_count if event.usage_metadata else 0))
    elapsed = round(time.perf_counter()-start, 3)
    saved = await runner.session_service.get_session(app_name="app", user_id="student", session_id=session.id)
    if saved is None:
        raise LookupError(f"Missing ADK session {session.id}")
    calls = sum(s["author"] in {"writer","runtime","safety","lead","solo"} and bool(s["text"]) for s in trace)
    return Run(model=MODEL, request=request, state=dict(saved.state), trace=trace, calls=calls,
               seconds=elapsed, tokens=sum(s["tokens"] for s in trace))


def save(run: Run, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument("--mode", choices=["team", "solo"], default="team")
    args = parser.parse_args()
    agent = root_agent if args.mode == "team" else build_solo(model_client())
    run = asyncio.run(run_once(agent, args.request))
    path = Path("runs") / str(time.time_ns()) / f"{args.mode}_trace.json"
    save(run, path)
    state = run["state"]
    print(render(Result.model_validate(state["result"])) if "result" in state else state)
    print(path, run["calls"], run["tokens"], run["seconds"])


if __name__ == "__main__":
    main()

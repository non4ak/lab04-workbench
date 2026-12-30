import re

from google.adk import Context, Event
from google.genai import types

from .schemas import Draft, Result, Review, Verdict
from workbench.knowledge import retrieve, vault_path

MAX_DRAFTS = 3
TAG = re.compile(r"[\w./:-]+:[0-9][\w.-]*(?:@sha256:[0-9a-f]{64})?")


def format_issues(text: str) -> list[str]:
    instructions = [line.strip().split() for line in text.splitlines()
                    if line.strip() and not line.lstrip().startswith("#")]
    stages = [i for i, words in enumerate(instructions) if words[0].upper() == "FROM"]
    issues: list[str] = []
    aliases: set[str] = set()
    if len(stages) < 2:
        issues.append("Use at least two FROM stages.")
    for index in stages:
        parts = instructions[index]
        images = [word for word in parts[1:] if not word.startswith("--")]
        if not images or (images[0].lower() not in aliases and not TAG.fullmatch(images[0])):
            issues.append("Pin a numeric version in " + " ".join(parts))
        if len(images) == 3 and images[1].upper() == "AS":
            aliases.add(images[2].lower())
    final = instructions[stages[-1]:] if stages else []
    users = [words[1].split(":")[0].lower() for words in final
             if words[0].upper() == "USER" and len(words) == 2]
    if not users or not re.fullmatch(r"[a-z_][a-z0-9_-]*|[1-9][0-9]*", users[-1]) or users[-1] == "root":
        issues.append("Set an explicit non-root USER in the final stage.")
    return issues


def intake(ctx: Context, node_input: types.Content | str) -> Event:
    text = node_input if isinstance(node_input, str) else "".join(p.text or "" for p in node_input.parts or [])
    request = text.strip()
    if not 15 <= len(request) <= 2000:
        return Event(route="reject", output="Describe the application in 15-2000 characters.")
    ctx.state["request"] = request
    ctx.state["drafts"] = 0
    ctx.state["feedback"] = ""
    ctx.state["draft"] = {}
    return Event(route="ok", output=request)


def context(ctx: Context, node_input: str) -> Event:
    notes = retrieve(vault_path(), node_input + " Dockerfile deployment")
    ctx.state["sources"] = [note.path for note in notes]
    ctx.state["guidance"] = "\n".join(note.text for note in notes)
    return Event(output=node_input)


def format_check(ctx: Context, node_input: dict[str, object]) -> Event:
    draft = Draft.model_validate(node_input)
    count = ctx.state["drafts"] + 1
    ctx.state["drafts"] = count
    issues = format_issues(draft.dockerfile)
    ctx.state["issues"] = issues
    if not issues:
        return Event(route="ok", output=node_input)
    ctx.state["feedback"] = " ".join(issues)
    return Event(route="fix" if count < MAX_DRAFTS else "invalid", output=issues)


def gate(ctx: Context, node_input: dict[str, object]) -> Event:
    verdict = Verdict.model_validate(node_input)
    if verdict.decision == "APPROVE":
        ctx.state["stop"] = "approved"
    elif ctx.state["drafts"] >= MAX_DRAFTS:
        ctx.state["stop"] = "limit"
    else:
        ctx.state["feedback"] = " ".join(verdict.comments) or "Resolve all reviewer objections."
        return Event(route="revise", output=ctx.state["feedback"])
    return Event(route="publish", output=ctx.state["stop"])


def render(result: Result) -> str:
    lines = ["\x60\x60\x60dockerfile", result.draft.dockerfile, "\x60\x60\x60", "## Checks", *result.draft.checks,
             "## Runtime", *result.runtime.issues, "## Permissions", *result.safety.issues,
             "## Decision", result.verdict.decision, *result.verdict.comments]
    return "\n".join(lines)


def publish(ctx: Context) -> Event:
    result = Result(draft=Draft.model_validate(ctx.state["draft"]),
                    runtime=Review.model_validate(ctx.state["runtime"]),
                    safety=Review.model_validate(ctx.state["safety"]),
                    verdict=Verdict.model_validate(ctx.state["verdict"]))
    ctx.state["result"] = result.model_dump()
    report = render(result)
    ctx.state["report"] = report
    return Event(message=report, output=report)


def invalid(ctx: Context) -> Event:
    ctx.state["stop"] = "invalid"
    return Event(message="Draft limit reached. " + ctx.state["feedback"], output=ctx.state["issues"])


def reject(ctx: Context, node_input: str) -> Event:
    ctx.state["stop"] = "rejected"
    return Event(message=node_input, output=node_input)

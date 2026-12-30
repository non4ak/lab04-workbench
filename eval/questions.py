from pathlib import Path
import json
import time

from workbench.service import live

QUESTIONS = [
    "What should we exclude from the build context?",
    "Why should we use a non-root USER in a Dockerfile?",
    "How do Dockerfile stages separate build tools from runtime files?",
    "How can acceptance criteria describe observable conditions?",
    "Where should private keys and .env files go when building images?",
    "How do we choose a container port with restricted permissions?",
    "What should we copy into the final runtime image?",
    "What does traceability connect in a requirements specification?",
    "Why should we keep dependency manifests in the build context?",
    "What does the team recommend for an exec-form CMD?"
]


def main() -> None:
    Path("evidence").mkdir(exist_ok=True)
    service = live()
    for number, question in enumerate(QUESTIONS, 1):
        path = Path("evidence") / f"Q{number:02}.json"
        if path.exists():
            continue
        answer = service.ask(question)
        path.write_text(json.dumps({"question": question, "answer": answer.text,
                                    "sources": answer.sources, "id": answer.id}, indent=2), encoding="utf-8")
        Path("evidence/runs.csv").write_bytes(service.export_csv().encode())
        print(number, flush=True)
        time.sleep(7)


if __name__ == "__main__":
    main()

from pathlib import Path
import time

from workbench.service import live

CASES = [
    "Python 3.12 service with main.py and requirements.txt. Start python main.py on port 8000.",
    "Node 22 service with package.json, package-lock.json and server.js on port 3000. Use npm ci.",
    "Go 1.24 app with go.mod and main.go, no external dependencies. Compile static binary for port 8080.",
    "Java 21 Maven project pom.xml and src/, build target/library.jar. Use a JRE to run it on port 8081.",
    "Python 3.12 FastAPI with requirements.txt and main.py. Run uvicorn main:app on 0.0.0.0:8000.",
    "Node 22 worker with package.json, package-lock.json and worker.js, run node worker.js with production dependencies.",
    "Python 3.12 batch job with report.py using only the standard library. Run python report.py.",
    "Go 1.24 API with go.mod and cmd/api/main.go and no dependencies. CGO_ENABLED=0. Port 9090.",
    "Python 3.12 Flask service requirements.txt and api.py, gunicorn api:app on 0.0.0.0:8080.",
    "Node 22 service with package.json, package-lock.json and index.js on 8080. Use npm ci --omit=dev."
]


def main() -> None:
    Path("evidence").mkdir(exist_ok=True)
    service = live()
    for i, request in enumerate(CASES, 1):
        output = Path("evidence") / f"R{i:02}"
        if (output / "result.json").exists():
            continue
        print(i, flush=True)
        try:
            build = service.run_team(request, print)
        except ValueError as error:
            print("Review failed", i, str(error), flush=True)
            Path("evidence/runs.csv").write_bytes(service.export_csv().encode())
            continue
        output.mkdir(exist_ok=True, parents=True)
        (output / "result.json").write_text(build.result.model_dump_json(indent=2), encoding="utf-8")
        (output / "request.txt").write_text(request + "\n" + build.id + "\n" + "\n".join(build.sources), encoding="utf-8")
        Path("evidence/runs.csv").write_bytes(service.export_csv().encode())
        time.sleep(65)


if __name__ == "__main__":
    main()

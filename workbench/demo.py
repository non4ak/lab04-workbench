import json
import os
import shutil
from collections.abc import AsyncGenerator
from pathlib import Path

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from .service import Workbench

EXAMPLE = "Python 3.12 service with main.py and requirements.txt. Start python main.py on port 8000."
SAMPLE = """FROM python:3.12-slim AS build
WORKDIR /src
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
WORKDIR /srv
COPY --from=build /install /usr/local
COPY main.py .
EXPOSE 8000
USER 10001
CMD ["python", "main.py"]
"""


class DemoModel(BaseLlm):
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        role = str(llm_request.config.system_instruction)
        response: dict[str, object]
        if "Build author" in role:
            response = {"dockerfile": SAMPLE, "checks": ["docker build -t api .", "docker run --rm -p 8000:8000 api"]}
        elif "Release lead" in role:
            response = {"decision": "APPROVE", "comments": ["Verify the service on port 8000 before release."]}
        else:
            response = {"issues": []}
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=json.dumps(response))]))


def demo() -> Workbench:
    db = Path(os.getenv("DEMO_DB", "data/demo.db"))
    vault = db.resolve().parent / "demo-vault"
    examples = Path(__file__).resolve().parents[1] / "vault" / "Deployment"
    samples = vault / "Deployment"
    if not samples.exists():
        shutil.copytree(examples, samples, dirs_exist_ok=True)
    return Workbench(db, DemoModel(model="demo"), vault)

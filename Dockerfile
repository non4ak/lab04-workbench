FROM python:3.12-slim AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /usr/local/bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-editable

FROM python:3.12-slim
WORKDIR /srv
RUN useradd --create-home --uid 10001 workbench && mkdir -p /data /vault && chown workbench /data /vault
COPY --from=dependencies /srv/.venv .venv
COPY app app
COPY kb kb
COPY workbench workbench
COPY tests/demo_app.py tests/demo_app.py
COPY .streamlit .streamlit
COPY streamlit_app.py run_cli.py ./
COPY --chown=10001:10001 vault/ /vault/
ENV PATH="/srv/.venv/bin:$PATH" OBSIDIAN_VAULT=/vault WORKBENCH_DB=/data/workbench.db DEMO_DB=/data/demo.db PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8501
ENTRYPOINT ["streamlit", "run"]
CMD ["streamlit_app.py", "--server.address=0.0.0.0"]

from collections.abc import Callable
from pathlib import Path
import statistics

from google.genai.errors import APIError
import httpx
import streamlit as st

from .demo import EXAMPLE
from .knowledge import link
from .service import Answer, Build, IGNORE, LIMIT, Workbench, bundle, dockerfile


def sources(vault: Path, paths: list[str]) -> None:
    for path in paths:
        st.markdown(f":material/article: [{Path(path).stem}]({link(vault, path)})")


def feedback(service: Workbench, key: str) -> None:
    field = "vote_" + key

    def submit() -> None:
        service.rate(key, st.session_state[field])

    st.feedback("thumbs", key=field, on_change=submit)


def chat(service: Workbench) -> None:
    st.subheader("Ask the team vault")
    st.caption("Find a deployment rule and open its original note in Obsidian.")
    messages: list[tuple[str, Answer]] = st.session_state.setdefault("messages", [])
    query = st.chat_input("What should we exclude from the build context?", max_chars=500)
    if query and len(query.strip()) < 2:
        st.error("Ask a question of 2 to 500 characters.")
    elif query:
        with st.spinner("Looking up notes…"):
            messages.append((query, service.ask(query)))
    for question, answer in reversed(messages):
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            st.text(answer.text)
            sources(service.vault, answer.sources)
            feedback(service, answer.id)


def review(service: Workbench, build: Build) -> None:
    result = build.result
    approved = result.verdict.decision == "APPROVE"
    left, right = st.columns([1.7, 1])
    with left:
        st.markdown("#### Dockerfile")
        st.code(dockerfile(build), language="docker")
        st.download_button("Download Dockerfile", dockerfile(build), "Dockerfile", "text/plain", disabled=not approved)
    with right:
        st.markdown("#### .dockerignore")
        st.code(IGNORE, language="text")
        st.download_button("Download .dockerignore", IGNORE, ".dockerignore", "text/plain", disabled=not approved)
    if approved:
        st.success("Agent review passed. Check both files and the proposed commands before use.")
        st.download_button("Download both files (.zip)", bundle(build), "deployment.zip", "application/zip")
        st.caption("The ZIP preserves the leading dot in .dockerignore on Windows.")
    else:
        st.warning("Revision required. Resolve the findings and run the team again.")
    for item in result.runtime.issues + result.safety.issues + result.verdict.comments:
        st.text(item)
    st.code("\n".join(result.draft.checks), language="bash")
    with st.expander("Context from the team vault"):
        sources(service.vault, build.sources)
    st.caption(f"{build.seconds:.2f} seconds  ·  {build.calls} model responses  ·  {build.tokens:,} tokens")
    saved = st.session_state.get("saved_" + build.id)
    if saved:
        st.success(f"Saved in Inbox/{saved}")
        sources(service.vault, ["Inbox/" + saved])
    else:
        consent = st.checkbox("I reviewed both files and approve saving this version.", key="ok_" + build.id,
                              disabled=not approved)
        if st.button("Save to Inbox", disabled=not (approved and consent), type="primary"):
            st.session_state["saved_" + build.id] = service.save(build, consent).name
            st.rerun()
    feedback(service, build.id)


def team(service: Workbench) -> None:
    remaining = LIMIT - st.session_state.setdefault("used", 0)
    st.subheader("Prepare a container build")
    st.caption(f"{remaining} of {LIMIT} team runs left in this session. Omit credentials and private data.")
    if remaining <= 0:
        st.info("Session limit reached. Open a new session to run another review.")
    with st.form("team"):
        request = st.text_area("Runtime, files and startup command", value=EXAMPLE, max_chars=2000, height=100)
        submit = st.form_submit_button("Run agent team", type="primary", disabled=remaining <= 0)
    if submit and remaining > 0:
        if len(request.strip()) < 15:
            st.error("Describe the application in at least 15 characters.")
            return
        st.session_state.used += 1
        st.session_state["submitted"] = request
        st.session_state.pop("build", None)
        with st.status("Preparing build files", expanded=True) as status:
            labels = {"context": "Retrieving vault notes", "writer": "Drafting Dockerfile",
                      "format_check": "Checking image tags and USER", "runtime": "Reviewing runtime",
                      "safety": "Checking permissions", "lead": "Reviewing findings",
                      "publish": "Preparing preview"}

            def progress(path: str) -> None:
                node = path.split("/")[-1].split("@")[0]
                if node in labels:
                    status.write(labels[node])

            build = service.run_team(request, progress)
            status.update(label="Team finished", state="complete", expanded=False)
        st.session_state.build = build
        st.rerun()
    if "build" in st.session_state:
        st.caption("Preview generated for this submitted request")
        st.text(st.session_state["submitted"])
        review(service, st.session_state.build)


def history(service: Workbench) -> None:
    rows = [dict(row) for row in service.history()]
    st.subheader("Run history")
    if not rows:
        st.info("Ask a question or run the team to see measurements here.")
        return
    team_rows = [row for row in rows if row["kind"] == "team"]
    votes = [row["rating"] for row in rows if row["rating"] is not None]
    a, b, c, d = st.columns(4)
    a.metric("Team runs", len(team_rows))
    b.metric("Mean team time", f"{statistics.mean(r['seconds'] for r in team_rows):.1f} s" if team_rows else "N/A")
    c.metric("Mean team calls", f"{statistics.mean(r['llm_calls'] for r in team_rows):.1f}" if team_rows else "N/A")
    d.metric(f"Positive ratings ({len(votes)})", f"{statistics.mean(votes):.0%}" if votes else "N/A")
    st.dataframe(rows, column_order=["created","kind","status","seconds","llm_calls","tokens","sources","rating","saved","model","id"],
                 hide_index=True, width="stretch")
    st.download_button("Export CSV", service.export_csv(), "runs.csv", "text/csv")


def render_tab(render: Callable[[Workbench], None], service: Workbench) -> None:
    try:
        render(service)
    except (APIError, httpx.HTTPError, RuntimeError) as error:
        st.error(f"Model request failed ({type(error).__name__}). Check connectivity and quota, then retry.")
    except (OSError, ValueError) as error:
        st.error(str(error))


def show(service: Workbench) -> None:
    st.set_page_config(page_title="Dockyard | Deployment", page_icon="📦", layout="wide")
    st.markdown("""<style>
    .block-container {max-width:1120px;padding-top:4.2rem;padding-bottom:3rem}
    h1 {letter-spacing:-.04em}
    div[data-testid="stMetric"] {background:#eff8f6;padding:14px;border-radius:12px}
    div[data-testid="stTabs"] button p {font-weight:600}
    </style>""", unsafe_allow_html=True)
    st.badge("DOCKYARD   /   DEVOPS   /   " + service.model.model.upper(), icon=":material/deployed_code:", color="green")
    st.title("Deployment workbench")
    if service.model.model == "demo":
        st.info("Offline demo · The team returns a fixed Python example. Chat shows local excerpts.")
    else:
        st.caption("Gemini receives your input and selected note excerpts. Review generated commands before running them.")
    knowledge, builds, log = st.tabs(["Knowledge base", "Agent team", "History & metrics"])
    with knowledge:
        render_tab(chat, service)
    with builds:
        render_tab(team, service)
    with log:
        render_tab(history, service)

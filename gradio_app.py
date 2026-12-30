from pathlib import Path
import csv
import io
import sys
import tempfile

import gradio as gr

from workbench.demo import EXAMPLE, demo
from workbench.service import Build, IGNORE, LIMIT, Workbench, bundle, dockerfile, live


def interface(service: Workbench) -> gr.Blocks:
    def ask(query: str) -> tuple[str, str, str]:
        answer = service.ask(query)
        return answer.text, "\n".join(answer.sources), answer.id

    def prepare(request: str, used: int) -> tuple[Build, str, str, str, str | None, int, str, bool]:
        if used >= LIMIT:
            raise gr.Error("Session run limit reached.")
        build = service.run_team(request, print)
        result = build.result
        package = None
        if result.verdict.decision == "APPROVE":
            path = Path(tempfile.mkdtemp()) / "deployment.zip"
            path.write_bytes(bundle(build))
            package = str(path)
        findings = [result.verdict.decision, *result.verdict.comments, *result.runtime.issues,
                    *result.safety.issues, *result.draft.checks, *build.sources]
        return build, dockerfile(build), IGNORE, "\n".join(findings), package, used + 1, build.id, False

    def confirm(build: Build | None, approved: bool) -> str:
        if build is None or not approved:
            raise gr.Error("Run the team and confirm both files first.")
        return "Saved in Inbox/" + service.save(build, approved).name

    def rate(key: str, vote: str | None) -> str:
        if not key:
            raise gr.Error("Ask a question or run the team first.")
        if vote not in ("Useful", "Needs work"):
            raise gr.Error("Select a rating before submitting.")
        service.rate(key, int(vote == "Useful"))
        return "Rating recorded."

    def history() -> tuple[list[list[str]], str]:
        report = service.export_csv()
        path = Path(tempfile.mkdtemp()) / "runs.csv"
        path.write_bytes(report.encode())
        return list(csv.reader(io.StringIO(report)))[1:], str(path)

    with gr.Blocks(title="Dockyard") as page:
        gr.Markdown("# Deployment workbench\n" + service.model.model + " · Review both files before use.")
        current = gr.State()
        used = gr.State(0)
        key = gr.State("")
        with gr.Tab("Knowledge base"):
            question = gr.Textbox(label="Question")
            search = gr.Button("Search notes")
            answer = gr.Textbox(label="Answer", interactive=False)
            notes = gr.Textbox(label="Vault paths", interactive=False)
            search.click(ask, question, [answer, notes, key])
        with gr.Tab("Agent team"):
            request = gr.Textbox(value=EXAMPLE, label="Runtime, files and command", lines=3)
            start = gr.Button("Run agent team", variant="primary")
            code = gr.Code(language="dockerfile", label="Dockerfile", interactive=False)
            ignore = gr.Textbox(label=".dockerignore", interactive=False)
            review = gr.Textbox(label="Review, checks and sources", interactive=False)
            download = gr.File(label="Deployment package")
            approval = gr.Checkbox(label="I approve both files")
            start.click(prepare, [request, used], [current, code, ignore, review, download, used, key, approval],
                        concurrency_limit=1)
            gr.Button("Save to Inbox").click(confirm, [current, approval], gr.Textbox(label="Saved note"))
        with gr.Tab("History & metrics"):
            grid = gr.Dataframe(headers=service.export_csv().splitlines()[0].split(","), interactive=False)
            export = gr.File(label="CSV")
            gr.Button("Refresh history").click(history, outputs=[grid, export])
        vote = gr.Radio(["Useful", "Needs work"], label="Rate the last response")
        feedback = gr.Textbox(label="Feedback", interactive=False)
        key.change(lambda: (None, ""), outputs=[vote, feedback])
        gr.Button("Submit rating").click(rate, [key, vote], feedback)
    return page


if __name__ == "__main__":
    interface(demo() if "--demo" in sys.argv else live()).launch(server_name="127.0.0.1", share=False, footer_links=[])

from pathlib import Path
import csv
import io

import gradio as gr
import pytest
from streamlit.testing.v1 import AppTest

from gradio_app import interface
from workbench.demo import EXAMPLE, DemoModel, demo
from workbench.knowledge import link
from workbench.service import IGNORE, LIMIT, Workbench, dockerfile
from eval.sus import score


def test_sus_scale() -> None:
    assert score([4, 2] * 5) == 75
    with pytest.raises(ValueError):
        score([0] * 10)


def test_ui_feedback(bench: Workbench) -> None:
    page = app(bench)
    page.chat_input[0].set_value("build context").run()
    page.feedback[0].set_value(1).run()
    assert bench.history()[0]["rating"] == 1


@pytest.fixture
def bench(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Workbench:
    vault = tmp_path / "Team vault"
    vault.mkdir()
    (vault / "Dockerfile rules.md").write_text("# Dockerfile\nKeep credentials outside the build context.", encoding="utf-8")
    monkeypatch.setenv("OBSIDIAN_VAULT", str(vault))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return Workbench(tmp_path / "log.db", DemoModel(model="demo"))


def app(bench: Workbench) -> AppTest:
    page = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=30)
    page.session_state["service"] = bench
    return page.run()


def test_sources(bench: Workbench) -> None:
    answer = bench.ask("build context")
    assert answer.sources == ["Dockerfile rules.md"]
    assert "credentials" in answer.text
    assert link(bench.vault, answer.sources[0]).endswith("vault=Team%20vault&file=Dockerfile%20rules.md")


def test_unknown(bench: Workbench) -> None:
    assert not bench.ask("xyzzy").sources
    assert bench.history()[0]["llm_calls"] == 0


def test_graph_context_and_review(bench: Workbench) -> None:
    steps: list[str] = []
    build = bench.run_team(EXAMPLE, steps.append)
    assert build.sources == ["Dockerfile rules.md"]
    assert build.calls == 4
    for role in ["context", "writer", "runtime", "safety", "lead"]:
        assert any(role in name for name in steps)


def test_export(bench: Workbench) -> None:
    build = bench.run_team(EXAMPLE, print)
    assert dockerfile(build).startswith("FROM ")
    assert "USER 10001" in dockerfile(build)
    assert {".env", ".git", "*.key", "node_modules"} <= set(IGNORE.splitlines())


def test_confirmation(bench: Workbench) -> None:
    build = bench.run_team(EXAMPLE, print)
    with pytest.raises(PermissionError):
        bench.save(build, False)
    assert not (bench.db.parent / "Team vault/Inbox").exists()
    note = bench.save(build, True)
    assert dockerfile(build) in note.read_text(encoding="utf-8")
    assert "Inbox/" + note.name in bench.ask("10001").sources
    with pytest.raises(ValueError, match="already saved"):
        bench.save(build, True)


def test_log(bench: Workbench) -> None:
    answer = bench.ask("build context")
    bench.rate(answer.id, 0)
    assert bench.history()[0]["rating"] == 0
    bench.rate(answer.id, 1)
    rows = list(csv.DictReader(io.StringIO(bench.export_csv())))
    assert len(rows) == 1 and rows[0]["rating"] == "1"
    assert "build context" not in bench.export_csv()


def test_tabs(bench: Workbench) -> None:
    page = app(bench)
    assert [t.label for t in page.tabs] == ["Knowledge base", "Agent team", "History & metrics"]
    assert not page.exception


def test_chat_survives_rerun(bench: Workbench) -> None:
    page = app(bench)
    page.chat_input[0].set_value("build context").run()
    page.run()
    assert len(page.chat_message) == 2 and len(bench.history()) == 1
    assert any("obsidian://" in item.value for item in page.markdown)


def test_team_confirmation(bench: Workbench) -> None:
    page = app(bench)
    page.button[0].click().run()
    assert not page.exception and page.button[1].disabled
    assert len(page.get("download_button")) == 4
    page.checkbox[0].check().run()
    assert not page.button[1].disabled
    page.button[1].click().run()
    assert page.success and bench.history()[0]["saved"] == 1
    assert len(bench.history()) == 1


def test_limit(bench: Workbench) -> None:
    page = app(bench)
    page.session_state["used"] = LIMIT
    page.run()
    assert page.button[0].disabled


def test_no_key(bench: Workbench) -> None:
    page = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=30).run()
    assert "GEMINI_API_KEY" in page.error[0].value and not page.exception


def test_missing_gradio_rating(bench: Workbench) -> None:
    answer = bench.ask("build context")
    page = interface(bench)
    rate = next(event.fn for event in page.fns.values() if event.fn.__name__ == "rate")
    with pytest.raises(gr.Error, match="Select a rating"):
        rate(answer.id, None)
    assert bench.history()[0]["rating"] is None
    rate(answer.id, "Needs work")
    assert bench.history()[0]["rating"] == 0
    rate(answer.id, "Useful")
    assert bench.history()[0]["rating"] == 1


def test_chat_error_keeps_other_tabs_available(bench: Workbench) -> None:
    page = app(bench)
    page.chat_input[0].set_value("build context").run()
    page.chat_input[0].set_value("x").run()
    assert page.error and not page.exception
    assert len(page.chat_message) == 2
    assert page.button[0].label == "Run agent team"
    assert page.get("download_button")[0].label == "Export CSV"
    assert len(bench.history()) == 1


def test_cyrillic_query(bench: Workbench) -> None:
    note = bench.db.parent / "Team vault" / "Збирання.md"
    note.write_text("# Контекст збірки\nВиключити приватні ключі.", encoding="utf-8")
    answer = bench.ask("Які файли виключити з контексту збірки?")
    assert answer.sources == [note.name]
    assert "ключі" in answer.text


def test_demo_isolated_from_live_vault(bench: Workbench, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_DB", str(bench.db.parent / "demo.db"))
    offline = demo()
    assert "Dockerfile rules.md" not in offline.ask("credentials").sources
    build = offline.run_team(EXAMPLE, lambda _: None)
    assert build.sources and "Dockerfile rules.md" not in build.sources
    note = offline.save(build, True)
    assert not (bench.db.parent / "Team vault/Inbox").exists()
    assert not bench.ask("10001").sources
    assert "Inbox/" + note.name in demo().ask("10001").sources

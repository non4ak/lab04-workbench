import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile
from urllib.request import urlopen
from urllib.error import URLError

from playwright.sync_api import expect, sync_playwright


def main() -> None:
    url = "http://127.0.0.1:8556"
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        env = dict(os.environ, OBSIDIAN_VAULT=folder, DEMO_DB=str(Path(folder, "demo.db")))
        Path(folder, "Build context.md").write_text("# Build context\nExclude .env files from the build context.", encoding="utf-8")
        server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "tests/demo_app.py",
                                   "--server.address", "127.0.0.1", "--server.port", "8556"], env=env)
        try:
            for attempt in range(50):
                try:
                    with urlopen(url + "/_stcore/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except URLError as error:
                    if server.poll() is not None or attempt == 49:
                        raise ConnectionError("Demo server unavailable") from error
                    time.sleep(.3)
            browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome"))
            page = browser.new_page(viewport={"width": 1200, "height": 860})
            page.set_default_timeout(30000)
            page.goto(url)
            question = page.get_by_placeholder("What should we exclude from the build context?")
            question.fill("What should we exclude from the build context?")
            question.press("Enter")
            expect(page.get_by_text("Exclude .env files", exact=False)).to_be_visible()
            page.get_by_role("tab", name="Agent team").click()
            page.get_by_text("Run agent team", exact=True).click()
            save = page.get_by_role("button", name="Save to Inbox")
            expect(save).to_be_disabled()
            for name in ["Dockerfile", ".dockerignore"]:
                with page.expect_download() as download:
                    page.get_by_text("Download " + name, exact=True).click()
                assert download.value.suggested_filename.lstrip(".") == name.lstrip(".")
                assert download.value.path().stat().st_size > 0
            with page.expect_download() as package:
                page.get_by_text("Download both files (.zip)", exact=True).click()
            with ZipFile(package.value.path()) as archive:
                assert set(archive.namelist()) == {"Dockerfile", ".dockerignore"}
            page.get_by_text("I reviewed both files", exact=False).click()
            save.click()
            expect(page.get_by_text("Saved in Inbox/", exact=False)).to_be_visible()
            assert len(list(Path(folder, "Inbox").glob("*.md"))) == 1
            page.get_by_role("tab", name="History & metrics").click()
            with page.expect_download() as report:
                page.get_by_text("Export CSV").click()
            assert b"approved" in report.value.path().read_bytes()
            browser.close()
            print("PASS: chat, team, downloads, approval, Inbox and CSV")
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()

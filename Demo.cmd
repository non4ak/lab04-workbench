@echo off
cd /d "%~dp0"
uv run --frozen --python 3.12 streamlit run tests/demo_app.py --server.headless=false --server.address=localhost
if errorlevel 1 pause

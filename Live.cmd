@echo off
cd /d "%~dp0"
uv run --frozen --python 3.12 streamlit run streamlit_app.py --server.headless=false
if errorlevel 1 pause

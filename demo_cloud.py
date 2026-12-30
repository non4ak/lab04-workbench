"""Public sample restricted to deployment examples."""
from kb.indexer import SESSION_VAULT
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil

import streamlit as st

from workbench.demo import DemoModel
from workbench.service import Workbench
from workbench.ui import show

if "sandbox" not in st.session_state:
    st.session_state.sandbox = TemporaryDirectory()
    shutil.copytree("vault/Deployment", Path(st.session_state.sandbox.name) / "Deployment")
folder = Path(st.session_state.sandbox.name)
token = SESSION_VAULT.set(folder)
try:
    show(Workbench(folder / "demo.db", DemoModel(model="demo")))
finally:
    SESSION_VAULT.reset(token)

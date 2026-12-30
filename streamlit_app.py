import streamlit as st

from workbench.service import Workbench, live
from workbench.ui import show


@st.cache_resource
def service() -> Workbench:
    return live()


if "service" in st.session_state:
    show(st.session_state.service)
else:
    try:
        workbench = service()
    except ValueError as error:
        st.error(str(error))
        st.code("uv run streamlit run tests/demo_app.py")
        st.stop()
    show(workbench)

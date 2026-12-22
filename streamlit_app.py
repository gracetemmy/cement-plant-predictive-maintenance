"""Entry point: `streamlit run streamlit_app.py`."""
import streamlit as st

st.set_page_config(page_title="Reliability Early Warning", page_icon=":material/precision_manufacturing:",
                   layout="wide", initial_sidebar_state="expanded")

from app import state, ui  # noqa: E402
from pdm import config as C  # noqa: E402
from pdm.model import ModelNotBuiltError  # noqa: E402

ui.inject_css()

st.logo(str(C.ROOT / "assets" / "logo.svg"), size="large", icon_image=str(C.ROOT / "assets" / "icon.svg"))

try:
    b = state.bundle()
except ModelNotBuiltError as exc:
    st.error(str(exc))
    st.stop()
for w in b.warnings:
    st.warning(w)

V = "app/views/"
pages = {
    "Monitor": [
        st.Page(V + "overview.py", title="Fleet overview", icon=":material/dashboard:", default=True),
        st.Page(V + "early_warning.py", title="Early warning", icon=":material/notifications_active:"),
        st.Page(V + "machines.py", title="Machine monitor", icon=":material/precision_manufacturing:"),
    ],
    "Analyse": [
        st.Page(V + "predict.py", title="Run predictions", icon=":material/upload_file:"),
        st.Page(V + "explain.py", title="Explainability", icon=":material/insights:"),
    ],
    "Share": [
        st.Page(V + "reports.py", title="Reports", icon=":material/description:"),
        st.Page(V + "about.py", title="About the model", icon=":material/info:"),
    ],
}
nav = st.navigation(pages)
nav.run()

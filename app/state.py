"""Cached loading of the model and reference data, plus the shared time selector."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from pdm import config as C
from pdm.model import ModelBundle, load_bundle
from pdm.risk import alert_episodes, categorize, snapshot


@st.cache_resource(show_spinner="Loading the model ...")
def bundle() -> ModelBundle:
    return load_bundle()


@st.cache_resource(show_spinner="Loading hold-out scores ...")
def reference() -> pd.DataFrame:
    """Model scores for Oct-Dec 2015 (months the model never trained on). Read-only."""
    df = pd.read_parquet(C.REFERENCE_SCORES_PATH)
    df["level"] = categorize(df["risk"], bundle().thresholds("full")).to_numpy()
    return df


@st.cache_resource(show_spinner=False)
def logs() -> dict[str, pd.DataFrame]:
    d = {}
    for name in ("errors", "maint", "failures"):
        d[name] = pd.read_csv(C.ANALYSIS_DIR / f"PdM_{name}.csv", parse_dates=["datetime"])
    d["machines"] = pd.read_csv(C.ANALYSIS_DIR / "PdM_machines.csv")
    return d


def thresholds() -> dict:
    return bundle().thresholds("full")


def time_bounds() -> tuple[pd.Timestamp, pd.Timestamp]:
    ref = reference()
    return ref["datetime"].min(), ref["datetime"].max()


@st.cache_data(show_spinner=False)
def fleet_snapshot(as_of: pd.Timestamp) -> pd.DataFrame:
    snap = snapshot(reference(), as_of)
    return snap.merge(logs()["machines"][["machineID", "model"]], on="machineID", how="left")


@st.cache_data(show_spinner=False)
def alerts(as_of: pd.Timestamp) -> pd.DataFrame:
    lg = logs()
    start = time_bounds()[0]
    maint = lg["maint"][lg["maint"]["datetime"] >= start]
    return alert_episodes(reference(), maint, lg["failures"], thresholds(), as_of)


def as_of() -> pd.Timestamp:
    """Moment in the hold-out period the monitoring pages show. Set in the sidebar."""
    lo, hi = time_bounds()
    if "as_of" not in st.session_state:
        # The final block (1 Jan 2016 06:00) holds a single hourly reading; open on the last complete one.
        st.session_state["as_of"] = hi - pd.Timedelta(hours=3)
    return st.session_state["as_of"]


def as_of_control() -> None:
    lo, hi = time_bounds()
    cur = as_of()
    with st.sidebar:
        st.markdown('<div class="side-label">Replay moment</div>', unsafe_allow_html=True)
        d = st.date_input("Date", value=cur.date(), min_value=lo.date(), max_value=hi.date(),
                          format="DD/MM/YYYY", label_visibility="collapsed")
        hours = [f"{h:02d}:00" for h in range(0, 24, 3)]
        h = st.selectbox("Time", hours, index=hours.index(f"{cur.hour // 3 * 3:02d}:00"),
                         label_visibility="collapsed")
        new = min(max(pd.Timestamp(f"{d} {h}"), lo), hi)
        if new != cur:
            st.session_state["as_of"] = new
            st.rerun()
        st.caption("Shows the fleet as the system saw it at this moment, using scores for "
                   "Oct–Dec 2015, months the model never trained on.")

"""Dashboard building blocks used on more than one page."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from app import ui
from pdm import charts, explain
from pdm import config as C
from pdm.model import ModelBundle

PLOT_CFG = charts.PLOT_CONFIG
MACHINE_PAGE = "app/views/machines.py"


def chart(fig, key: str | None = None) -> None:
    """Show a chart with the zoom / pan / download toolbar."""
    st.plotly_chart(fig, width="stretch", config=PLOT_CFG, key=key)


def drill_chart(fig, key: str) -> None:
    """Show a chart where clicking a machine opens it in Machine monitor.
    Each clickable point carries the machine ID as the first item of its customdata."""
    event = st.plotly_chart(fig, width="stretch", config=PLOT_CFG, key=key,
                            on_select="rerun", selection_mode="points")
    points = (event or {}).get("selection", {}).get("points", []) if isinstance(event, dict) else \
        getattr(getattr(event, "selection", None), "points", []) or []
    for p in points:
        mid = _machine_from_point(p)
        if mid is not None:
            open_machine(mid, key)


def _machine_from_point(p) -> int | None:
    cd = p.get("customdata") if isinstance(p, dict) else None
    if isinstance(cd, (list, tuple)) and cd:
        cd = cd[0]
    try:
        return int(float(cd))
    except (TypeError, ValueError):
        x = str(p.get("x", "")) if isinstance(p, dict) else ""
        return int(x[1:]) if x.startswith("M") and x[1:].isdigit() else None


def open_machine(mid: int, chart_key: str | None = None) -> None:
    st.session_state["machine_id"] = int(mid)
    if chart_key and chart_key in st.session_state:
        del st.session_state[chart_key]      # so coming back does not re-trigger the click
    st.switch_page(MACHINE_PAGE)


def explanation(bundle: ModelBundle, row: pd.Series, level: str, variant: str = "full", key: str = "") -> None:
    """Why this machine has its score: what-if contributions, summary and evidence."""
    contrib = explain.group_contributions(bundle, row, variant)
    evidence = explain.evidence_table(bundle, row)
    st.markdown(explain.plain_summary(contrib, evidence, level, float(row["risk"])))
    a, b = st.columns([1.1, 1], gap="large")
    with a:
        ui.section("What moves this score", "Change in the score if one group of readings were set to typical "
                   "healthy values. Red bars push risk up; blue bars hold it down.")
        chart(charts.contribution_bars(contrib), key=f"contrib{key}")
    with b:
        ui.section("Readings against the normal range", "Normal range = middle 90% of healthy training periods.")
        ev = evidence[evidence["feature"].isin(_evidence_features(contrib))].copy()
        ev["Normal range"] = ev.apply(lambda r: f"{_f(r.normal_low)} – {_f(r.normal_high)}", axis=1)
        tbl = pd.DataFrame({"Reading": ev["reading"], "Value": ev["value"].map(_f),
                            "Normal range": ev["Normal range"], "State": ev["state"]})
        st.dataframe(tbl.style.map(_state_style, subset=["State"]), hide_index=True, width="stretch",
                     height=min(38 * len(tbl) + 38, 420))
    st.caption("This shows which inputs the model's score depends on for this machine. It is not proof of the cause; "
               "an inspection confirms it.")


def _evidence_features(contrib: pd.DataFrame) -> list[str]:
    top = contrib.head(3)["group"].tolist()
    keep = []
    for g in top:
        fs = C.FEATURE_GROUPS[g]
        keep += [f for f in fs if not f.endswith("_mean_72h")]
    return keep


def _state_style(v: str) -> str:
    if v == "Above normal" or v == "Below normal":
        return "color:#191919;font-weight:600;background-color:#fdf1d8"
    return "color:#666"


def _f(v: float) -> str:
    v = float(v)
    if abs(v) >= 100 or v.is_integer():
        return f"{v:,.0f}"
    return f"{v:,.1f}" if abs(v) >= 10 else f"{v:,.2f}"

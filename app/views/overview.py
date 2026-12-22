"""Fleet overview dashboard."""
import pandas as pd
import streamlit as st

from app import state, ui
from pdm import charts, risk
from pdm import config as C

state.as_of_control()
t = state.as_of()
th = state.thresholds()
snap = state.fleet_snapshot(t)
lg = state.logs()

ui.page_header("Fleet overview", "Every machine scored for the chance of failure within the next 48 hours.",
               f"As of {ui.fmt_ts(t)}")

if snap.empty:
    ui.empty_state("No scores at this moment", "Pick a later date in the sidebar.")
    st.stop()

counts = risk.level_counts(snap["level"])
n = len(snap)
alerts = state.alerts(t)
open_alerts = alerts[alerts["status"] == "Open"] if len(alerts) else alerts

c = st.columns(5)
with c[0]:
    ui.kpi("Machines monitored", n, "Scored every 3 hours")
with c[1]:
    ui.kpi("High risk", counts["Red"], "Inspect within 24 h", level="Red")
with c[2]:
    ui.kpi("Medium risk", counts["Amber"], "Inspect at next stop", level="Amber")
with c[3]:
    ui.kpi("Low risk", counts["Green"], "Normal operation", level="Green")
with c[4]:
    ui.kpi("Open alerts", len(open_alerts), "Closed only by maintenance")

st.write("")
left, right = st.columns([1, 1.25], gap="large")
with left:
    ui.section("Risk distribution", f"Share of the fleet at each level · {counts['Green'] / n:.0%} of machines "
               "currently at Green")
    st.plotly_chart(charts.level_bars(counts), width="stretch", config={"displayModeBar": False})
    ui.section("Risk score by machine", "All machines, highest first. Dotted lines mark the Amber and Red lines.")
    st.plotly_chart(charts.ranked_risk(snap, th), width="stretch", config={"displayModeBar": False})
with right:
    lo, _ = state.time_bounds()
    start = max(lo, t - pd.Timedelta(days=30))
    hist = risk.fleet_level_history(state.reference(), th, start, t)
    ui.section("Machines at Red and Amber, last 30 days", "Daily average of the 3-hourly counts.")
    st.plotly_chart(charts.fleet_history(hist), width="stretch", config={"displayModeBar": False})

    ui.section("Machines needing attention", "Highest risk first. Open a machine in Machine monitor for detail.")
    att = snap[snap["level"] != "Green"].copy()
    if att.empty:
        ui.empty_state("Nothing needs attention", "Every machine is at Green at this moment.")
    else:
        tbl = pd.DataFrame({
            "Machine": att["machineID"], "Level": att["level"].map(ui.level_label),
            "Risk (48 h)": att["risk"] * 100, "Model": att["model"], "Age (yrs)": att["age"],
            "Errors (24 h)": att["errors_24h"].astype(int),
        })
        st.dataframe(ui.style_levels(tbl), hide_index=True, width="stretch", height=min(38 * len(tbl) + 38, 300),
                     column_config={"Risk (48 h)": st.column_config.ProgressColumn(
                         "Risk (48 h)", format="%.1f%%", min_value=0, max_value=100)})

st.write("")
ui.section("Equipment indicators", "From the maintenance and error logs up to this moment.")
d30 = t - pd.Timedelta(days=30)
f30 = lg["failures"][(lg["failures"]["datetime"] > d30) & (lg["failures"]["datetime"] <= t)]
m30 = lg["maint"][(lg["maint"]["datetime"] > d30) & (lg["maint"]["datetime"] <= t)]
e24 = lg["errors"][(lg["errors"]["datetime"] > t - pd.Timedelta(hours=24)) & (lg["errors"]["datetime"] <= t)]
planned30 = len(m30) - len(f30)
k = st.columns(4)
with k[0]:
    ui.kpi("Failures, last 30 days", len(f30), f"{f30['machineID'].nunique()} machines affected")
with k[1]:
    ui.kpi("Planned replacements, 30 days", max(planned30, 0),
           f"{planned30 / max(len(m30), 1):.0%} of all replacements")
with k[2]:
    ui.kpi("Errors logged, last 24 h", len(e24), f"{e24['machineID'].nunique()} machines")
with k[3]:
    oldest = snap[[f"age_{c}" for c in C.COMPONENTS]].max(axis=1).median() / 24
    ui.kpi("Oldest part per machine", f"{oldest:,.0f} days", "Median days since replacement")

st.write("")
s1, s2 = st.columns(2, gap="large")
with s1:
    by_model = (snap.assign(flag=snap["level"] != "Green").groupby("model")
                .agg(share=("flag", "mean"), machines=("flag", "size")).reset_index())
    ui.section("Share flagged by machine model", "Amber or Red at this moment")
    st.plotly_chart(charts.segment_bars(by_model, "model", "share", "Machines flagged"),
                    width="stretch", config={"displayModeBar": False})
with s2:
    bands = pd.cut(snap["age"], [-1, 5, 10, 15, 25], labels=["0–5 yrs", "6–10 yrs", "11–15 yrs", "16–20 yrs"])
    by_age = (snap.assign(band=bands, flag=snap["level"] != "Green").groupby("band", observed=False)
              .agg(share=("flag", "mean")).reset_index())
    by_age["share"] = by_age["share"].fillna(0.0)
    ui.section("Share flagged by machine age", "Amber or Red at this moment")
    st.plotly_chart(charts.segment_bars(by_age, "band", "share", "Machines flagged"),
                    width="stretch", config={"displayModeBar": False})

ui.footer()

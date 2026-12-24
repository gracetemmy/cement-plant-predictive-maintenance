"""Fleet overview dashboard."""
import pandas as pd
import streamlit as st

from app import components, state, ui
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

# --- One filter row: scopes every chart and table below it ---------------------
st.write("")
f1, f2, f3 = st.columns([1.3, 1.6, 1])
with f1:
    levels = st.pills("Risk level", [ui.level_label(l) for l in C.RISK_LEVELS], selection_mode="multi",
                      default=[ui.level_label(l) for l in C.RISK_LEVELS], key="ov_levels")
with f2:
    models = st.multiselect("Machine model", C.MACHINE_MODELS, default=C.MACHINE_MODELS, key="ov_models")
with f3:
    age_lo, age_hi = int(snap["age"].min()), int(snap["age"].max())
    ages = st.slider("Machine age (years)", age_lo, age_hi, (age_lo, age_hi), key="ov_age")
chosen = [l.split(" ", 1)[1] for l in (levels or [])]
view = snap[snap["level"].isin(chosen) & snap["model"].isin(models or []) & snap["age"].between(*ages)]
ui.hint(f"Showing {len(view)} of {n} machines. Click any machine's dot or bar to open it in Machine monitor.")

if view.empty:
    ui.empty_state("No machines match these filters", "Widen the filters above to see machines again.")
    ui.footer()
    st.stop()

# --- Risk explorer + distribution ---------------------------------------------
left, right = st.columns([1.75, 1], gap="large")
with left:
    ui.section("Risk explorer", "Each dot is a machine: its risk against how long its oldest part has been in. "
               "Bigger dots logged more errors in the last 48 h. Drag to zoom, double-click to reset, "
               "click a legend item to hide that level.")
    components.drill_chart(charts.risk_explorer(view, th), key="ov_explorer")
with right:
    vcounts = risk.level_counts(view["level"])
    ui.section("Risk distribution", f"{len(view)} machines in view")
    components.chart(charts.level_bars(vcounts), key="ov_levelbars")
    ui.section("Needs attention")
    att = view[view["level"] != "Green"]
    if att.empty:
        ui.empty_state("Nothing needs attention", "Every machine in view is at Green.")
    else:
        tbl = pd.DataFrame({"Machine": att["machineID"], "Level": att["level"].map(ui.level_label),
                            "Risk (48 h)": att["risk"] * 100})
        st.dataframe(ui.style_levels(tbl), hide_index=True, width="stretch", height=min(36 * len(tbl) + 40, 230),
                     column_config={"Risk (48 h)": st.column_config.ProgressColumn(
                         "Risk (48 h)", format="%.1f%%", min_value=0, max_value=100)})
        pick = st.selectbox("Open a machine", att["machineID"].tolist(), index=None,
                            placeholder="Choose a machine to open ...", format_func=lambda i: f"Machine {i}",
                            label_visibility="collapsed", key="ov_open")
        if pick is not None:
            components.open_machine(pick)

# --- Fleet trend over time -----------------------------------------------------
lo, _ = state.time_bounds()
hist = risk.fleet_level_history(state.reference()[state.reference()["machineID"].isin(view["machineID"])],
                                th, lo, t)
ui.section("Machines at Red and Amber over time", "Daily average of the 3-hourly counts, for the machines in view. "
           "Use the buttons or drag the slider underneath to change the period.")
components.chart(charts.fleet_history(hist, initial_days=30), key="ov_history")

# --- Heatmap -------------------------------------------------------------------
hc1, hc2 = st.columns([3, 1])
with hc1:
    ui.section("Risk heatmap, last 30 days", "Each row is a machine, each column a day; darker = higher risk that day. "
               "Red crosses mark logged failures. Dark streaks usually end in a failure or a replacement.")
with hc2:
    rows = st.segmented_control("Rows", ["Top 25", "All in view"], default="Top 25", key="ov_heat_rows",
                                label_visibility="collapsed")
order = view.sort_values("risk", ascending=False)["machineID"].tolist()
if rows != "All in view":
    order = order[:25]
components.chart(charts.risk_heatmap(state.reference(), lg["failures"], order,
                                     max(lo, t - pd.Timedelta(days=30)), t), key="ov_heatmap")

# --- Ranked bars ---------------------------------------------------------------
ui.section("Risk score by machine", "Every machine in view, highest first. Click a bar to open that machine.")
components.drill_chart(charts.ranked_risk(view, th, height=340), key="ov_ranked")

# --- Equipment indicators --------------------------------------------------------
st.write("")
ui.section("Equipment indicators", "From the maintenance and error logs up to this moment, whole fleet.")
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
    by_model = (view.assign(flag=view["level"] != "Green").groupby("model")
                .agg(share=("flag", "mean")).reset_index())
    ui.section("Share flagged by machine model", "Amber or Red, machines in view")
    components.chart(charts.segment_bars(by_model, "model", "share", "Machines flagged"), key="ov_bymodel")
with s2:
    bands = pd.cut(view["age"], [-1, 5, 10, 15, 25], labels=["0–5 yrs", "6–10 yrs", "11–15 yrs", "16–20 yrs"])
    by_age = (view.assign(band=bands, flag=view["level"] != "Green").groupby("band", observed=False)
              .agg(share=("flag", "mean")).reset_index())
    by_age["share"] = by_age["share"].fillna(0.0)
    ui.section("Share flagged by machine age", "Amber or Red, machines in view")
    components.chart(charts.segment_bars(by_age, "band", "share", "Machines flagged"), key="ov_byage")

ui.footer()

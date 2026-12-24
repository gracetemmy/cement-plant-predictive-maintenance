"""Machine monitor: one machine's risk, readings, history and explanation."""
import pandas as pd
import streamlit as st

from app import components, state, ui
from pdm import charts
from pdm import config as C

state.as_of_control()
t = state.as_of()
th = state.thresholds()
snap = state.fleet_snapshot(t)
lg = state.logs()
ref = state.reference()
b = state.bundle()

ui.page_header("Machine monitor", "Sensor readings, risk history and the reasons behind one machine's score.",
               f"As of {ui.fmt_ts(t)}")

if snap.empty:
    ui.empty_state("No scores at this moment", "Pick a later date in the sidebar.")
    st.stop()

ids = snap.sort_values("machineID")["machineID"].tolist()
labels = {r.machineID: f"Machine {r.machineID}  ·  {ui.level_label(r.level)}  ·  {r.risk:.1%}" for r in snap.itertuples()}
default = st.session_state.get("machine_id", int(snap.iloc[0]["machineID"]))
c1, c2 = st.columns([2, 1])
with c1:
    mid = st.selectbox("Machine", ids, index=ids.index(default) if default in ids else 0,
                       format_func=lambda i: labels[i], help="Sorted by machine number. Label shows the current level.")
with c2:
    days = st.segmented_control("History shown", [3, 7, 14, 30], default=7, format_func=lambda d: f"{d} days")
    days = days or 7
st.session_state["machine_id"] = mid

row = snap[snap["machineID"] == mid].iloc[0]
lvl = row["level"]
fails = lg["failures"][lg["failures"]["machineID"] == mid]
maint = lg["maint"][lg["maint"]["machineID"] == mid]
last_fail = fails[fails["datetime"] <= t]["datetime"].max()

k = st.columns(5)
with k[0]:
    ui.kpi("Failure risk (48 h)", f"{row['risk']:.1%}", ui.level_label(lvl) + " · " + C.RISK_ACTIONS[lvl].split(".")[0],
           level=lvl)
with k[1]:
    ui.kpi("Machine", f"{row['model']}", f"{int(row['age'])} years in service")
with k[2]:
    ui.kpi("Errors, last 24 h", int(row["errors_24h"]), f"{int(row['errors_48h'])} in last 48 h")
with k[3]:
    ui.kpi("Rotation, 24 h mean", f"{row['rotate_mean_24h']:,.0f}", f"Drift {row['rotate_drift']:+.1f} vs 72 h mean")
with k[4]:
    ui.kpi("Last failure", "None logged" if pd.isna(last_fail) else pd.Timestamp(last_fail).strftime("%d %b %Y"),
           f"{len(fails)} failures in 2015")

st.write("")
start = t - pd.Timedelta(days=days)
lo, _ = state.time_bounds()
full = ref[(ref["machineID"] == mid) & (ref["datetime"] <= t)]
series = full[full["datetime"] > start]
fwin = fails[(fails["datetime"] > start) & (fails["datetime"] <= t)]
mwin = maint[(maint["datetime"] > start) & (maint["datetime"] <= t)]
fall = fails[(fails["datetime"] >= lo) & (fails["datetime"] <= t)]
mall = maint[(maint["datetime"] >= lo) & (maint["datetime"] <= t)]

ui.section("Risk over time", f"Scored every 3 hours since 1 Oct 2015, opening on the last {days} days. Use the "
           "buttons or the slider to move through time; drag on the chart to zoom. Crosses mark failures, "
           "triangles mark planned replacements; click the legend to hide either.")
components.chart(charts.machine_risk_trend(full, th, fall, mall, initial_days=days), key=f"mtrend{mid}")

tab1, tab2, tab3 = st.tabs(["Why this score", "Sensor readings", "Components and events"])
with tab1:
    components.explanation(b, row, lvl, key=f"m{mid}")
with tab2:
    ui.section("Sensor readings", f"Last {days} days. Light line: 3-hour average. Blue line: 24-hour mean. "
               "Shaded band: normal range from healthy training periods.")
    picked = st.pills("Sensors", list(charts.SENSOR_TITLES), selection_mode="multi",
                      default=list(charts.SENSOR_TITLES), format_func=lambda s: charts.SENSOR_TITLES[s],
                      key="m_sensors")
    if not picked:
        ui.empty_state("No sensor selected", "Choose at least one sensor above.")
    else:
        components.chart(charts.sensor_panels(series, b.meta["normal_range"], picked), key=f"msens{mid}")
with tab3:
    a, c = st.columns(2, gap="large")
    with a:
        ui.section("Component age", "Hours since each component was last replaced.")
        comp = pd.DataFrame({
            "Component": C.COMPONENTS,
            "Days since replaced": [row[f"age_{x}"] / 24 for x in C.COMPONENTS],
            "Fleet median (days)": [snap[f"age_{x}"].median() / 24 for x in C.COMPONENTS],
            "Failures in 2015": [int((fails["failure"] == x).sum()) for x in C.COMPONENTS],
        })
        st.dataframe(comp, hide_index=True, width="stretch",
                     column_config={"Days since replaced": st.column_config.NumberColumn(format="%.0f"),
                                    "Fleet median (days)": st.column_config.NumberColumn(format="%.0f")})
    with c:
        ui.section("Recent events", f"Errors, replacements and failures in the last {days} days.")
        errs = lg["errors"][(lg["errors"]["machineID"] == mid) & (lg["errors"]["datetime"] > start)
                            & (lg["errors"]["datetime"] <= t)]
        fail_keys = set(fwin["datetime"])
        ev = pd.concat([
            pd.DataFrame({"When": errs["datetime"], "Event": "Error", "Detail": errs["errorID"]}),
            pd.DataFrame({"When": mwin["datetime"],
                          "Event": ["Failure" if d in fail_keys else "Planned replacement" for d in mwin["datetime"]],
                          "Detail": mwin["comp"]}),
        ]).sort_values("When", ascending=False)
        if ev.empty:
            ui.empty_state("No events", "No errors, replacements or failures in this window.")
        else:
            st.dataframe(ev, hide_index=True, width="stretch",
                         column_config={"When": st.column_config.DatetimeColumn(format="DD MMM YYYY, HH:mm")})

ui.footer()

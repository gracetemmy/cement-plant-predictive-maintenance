"""Reports: downloadable fleet and machine-level outputs for the selected moment."""
import pandas as pd
import streamlit as st

from app import state, ui
from pdm import reporting

state.as_of_control()
t = state.as_of()
b = state.bundle()
snap = state.fleet_snapshot(t)
alerts = state.alerts(t)
ref = state.reference()

ui.page_header("Reports", "Export risk summaries and machine-level results for the selected moment.",
               f"As of {ui.fmt_ts(t)}")
if snap.empty:
    ui.empty_state("No scores at this moment", "Pick a later date in the sidebar.")
    st.stop()

stamp = t.strftime("%Y%m%d_%H%M")
summary = reporting.summary_counts(snap)
att = reporting.attention_list(snap)
open_a = alerts[alerts["status"] == "Open"] if len(alerts) else alerts

a, c = st.columns([1, 1], gap="large")
with a:
    ui.section("Fleet report", "Summary, machines needing attention and open alerts, as one printable page.")
    st.download_button("Download fleet report (HTML)",
                       reporting.fleet_html_report(snap, ui.fmt_ts(t), b.meta, "Hold-out replay (Oct–Dec 2015)",
                                                   machines=state.logs()["machines"], alerts=alerts),
                       file_name=f"fleet_report_{stamp}.html", mime="text/html", type="primary",
                       icon=":material/description:", width="stretch")
    st.caption("Open it in a browser and print or save as PDF.")
    ui.section("Risk summary")
    st.dataframe(summary.assign(risk_level=summary["risk_level"].map(ui.level_label)).rename(columns={
        "risk_level": "Level", "machines": "Machines", "share_pct": "Share (%)", "meaning": "What it means"}).pipe(
        ui.style_levels), hide_index=True, width="stretch",
        column_config={"Share (%)": st.column_config.NumberColumn(format="%.1f")})
with c:
    ui.section("Data exports (CSV)")
    exports = [
        ("Risk summary", reporting.summary_counts(snap), "risk_summary"),
        (f"Machines needing attention ({len(att)})", reporting.risk_table(att, ["model", "age", "errors_24h"]),
         "attention_list"),
        (f"All machines ({len(snap)})", reporting.risk_table(snap, ["model", "age", "errors_24h", "rotate_mean_24h",
                                                                    "rotate_drift"]), "all_machines"),
        (f"Open alerts ({len(open_a)})", open_a, "open_alerts"),
    ]
    for label, df, name in exports:
        st.download_button(label, reporting.to_csv_bytes(df), file_name=f"{name}_{stamp}.csv", mime="text/csv",
                           icon=":material/download:", width="stretch", key=name)

st.write("")
ui.section("Machine-level results", "Current score for every machine. Sort by any column.")
tbl = pd.DataFrame({"Machine": snap["machineID"], "Level": snap["level"].map(ui.level_label),
                    "Risk (48 h)": snap["risk"] * 100, "Model": snap["model"], "Age (yrs)": snap["age"],
                    "Errors (24 h)": snap["errors_24h"].astype(int), "Action": snap["level"].map(
                        lambda l: reporting.C.RISK_ACTIONS[l])})
st.dataframe(ui.style_levels(tbl), hide_index=True, width="stretch", height=420,
             column_config={"Risk (48 h)": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100)})

st.write("")
ui.section("Single-machine report", "Every 3-hour score and input for one machine across the hold-out months "
           "up to this moment.")
mcol, dcol = st.columns([2, 1])
with mcol:
    mid = st.selectbox("Machine", sorted(snap["machineID"].tolist()), label_visibility="collapsed",
                       format_func=lambda i: f"Machine {i}")
hist = ref[(ref["machineID"] == mid) & (ref["datetime"] <= t)].drop(columns=["label"])
with dcol:
    st.download_button(f"Machine {mid} history (CSV)", reporting.to_csv_bytes(reporting.risk_table(
        hist, [c for c in hist.columns if c not in ("machineID", "datetime", "risk", "level")])),
        file_name=f"machine_{mid}_history_{stamp}.csv", mime="text/csv", icon=":material/download:", width="stretch")

ui.footer()

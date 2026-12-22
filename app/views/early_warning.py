"""Early warning: risk levels, latched alerts and an honest outcome check."""
import pandas as pd
import streamlit as st

from app import state, ui
from pdm import risk

state.as_of_control()
t = state.as_of()
th = state.thresholds()
snap = state.fleet_snapshot(t)
lg = state.logs()
meta = state.bundle().meta

ui.page_header("Early warning", "Which machines are likely to fail within 48 hours, and what to do about it.",
               f"As of {ui.fmt_ts(t)}")

ui.level_cards(th)
st.write("")
pt = meta["thresholds"]["full"]
ui.notice(
    f"<b>What a score means.</b> The score is the model's estimate that this machine fails within the next 48 hours. "
    f"It is a probability, not a certainty. On the hold-out months, {pt['red_point']['precision']:.0%} of Red flags and "
    f"{pt['amber_point']['precision']:.0%} of Amber-or-higher flags came before a real failure, and the Amber line "
    f"caught {pt['amber_point']['recall']:.1%} of pre-failure periods. Some failures give no warning at all, "
    "so routine inspections continue.")

st.write("")
alerts = state.alerts(t)
open_a = alerts[alerts["status"] == "Open"] if len(alerts) else alerts
red_now = snap[snap["level"] == "Red"]

ui.section(f"Immediate inspection ({len(red_now)})", "Machines currently at Red. Inspect within 24 hours; "
           "a root cause analysis is required either way.")
if red_now.empty:
    ui.empty_state("No machine is at Red", "Nothing needs inspection within 24 hours at this moment.")
else:
    tbl = pd.DataFrame({
        "Machine": red_now["machineID"], "Level": red_now["level"].map(ui.level_label),
        "Risk (48 h)": red_now["risk"] * 100, "Errors (24 h)": red_now["errors_24h"].astype(int),
        "Rotation drift": red_now["rotate_drift"].round(1), "Model": red_now["model"], "Age (yrs)": red_now["age"],
    })
    st.dataframe(ui.style_levels(tbl), hide_index=True, width="stretch",
                 column_config={"Risk (48 h)": st.column_config.ProgressColumn(
                     "Risk (48 h)", format="%.1f%%", min_value=0, max_value=100),
                     "Rotation drift": st.column_config.NumberColumn(format="%+.1f")})

st.write("")
ui.section(f"Open alerts ({len(open_a)})",
           "An alert opens when a machine first reaches Amber and stays open until a maintenance record closes it, "
           "even if the score drops again. A recovered reading does not mean a recovered part.")
if open_a.empty:
    ui.empty_state("No open alerts", "Every alert raised so far has been closed by a maintenance record.")
else:
    tbl = pd.DataFrame({
        "Machine": open_a["machineID"], "Opened": open_a["opened"], "Peak level": open_a["peak_level"].map(ui.level_label),
        "Peak risk": open_a["peak_risk"] * 100, "Current risk": open_a["current_risk"] * 100,
        "Hours open": ((t - open_a["opened"]).dt.total_seconds() / 3600).round(0).astype(int),
    })
    st.dataframe(ui.style_levels(tbl, "Peak level"), hide_index=True, width="stretch",
                 column_config={
                     "Opened": st.column_config.DatetimeColumn(format="DD MMM YYYY, HH:mm"),
                     "Peak risk": st.column_config.NumberColumn(format="%.1f%%"),
                     "Current risk": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100)})

st.write("")
ui.section("Did the warnings come true?",
           "Hindsight check from the failure log: failures in the 48 hours after this moment, "
           "by the level each machine had at this moment.")
fut = risk.failures_within(lg["failures"], snap["machineID"], t, 48)
_, hi = state.time_bounds()
if t + pd.Timedelta(hours=48) > hi:
    st.caption("The failure log ends on 1 Jan 2016, so this check is incomplete for moments in the last two days.")
failed = set(fut["machineID"])
rows = []
for lvl in ["Red", "Amber", "Green"]:
    ids = set(snap.loc[snap["level"] == lvl, "machineID"])
    k = len(ids & failed)
    rows.append({"Level at this moment": ui.level_label(lvl), "Machines": len(ids),
                 "Failed within 48 h": k, "Share failed": (k / len(ids) * 100) if ids else 0.0})
st.dataframe(ui.style_levels(pd.DataFrame(rows), "Level at this moment"), hide_index=True, width="stretch",
             column_config={"Share failed": st.column_config.NumberColumn(format="%.0f%%")})

with st.expander(f"Alert history so far ({len(alerts)} alerts since 1 Oct 2015)"):
    if alerts.empty:
        st.write("No alerts yet.")
    else:
        hist = alerts.copy()
        st.dataframe(pd.DataFrame({
            "Machine": hist["machineID"], "Status": hist["status"], "Opened": hist["opened"], "Closed": hist["closed"],
            "Closed by": hist["closed_by"], "Peak level": hist["peak_level"].map(ui.level_label),
            "Peak risk": hist["peak_risk"] * 100}),
            hide_index=True, width="stretch",
            column_config={"Opened": st.column_config.DatetimeColumn(format="DD MMM, HH:mm"),
                           "Closed": st.column_config.DatetimeColumn(format="DD MMM, HH:mm"),
                           "Peak risk": st.column_config.NumberColumn(format="%.1f%%")})
        closed = hist[hist["status"] == "Closed"]
        if len(closed):
            st.caption(f"Of {len(closed)} closed alerts, {int((closed['closed_by'] != 'Planned replacement').sum())} "
                       f"ended in a logged failure and {int((closed['closed_by'] == 'Planned replacement').sum())} "
                       "in a planned replacement.")

ui.footer()

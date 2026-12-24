"""Run predictions on uploaded CSV files."""
import hashlib

import pandas as pd
import streamlit as st

from app import components, state, ui
from pdm import charts, reporting, risk
from pdm import config as C
from pdm.prediction import OUTPUT_COLUMNS, predict_upload
from pdm.validation import KIND_LABELS, read_csv, validate_set

b = state.bundle()
ui.page_header("Run predictions", "Upload your machines' operating data and score them with the trained model.",
               "48-hour failure risk")

with st.expander("File formats and sample data", expanded=False):
    st.markdown(
        "Upload these CSV files together. Column names are not case-sensitive, and extra columns are ignored.\n\n"
        "| File | Required columns | Needed? |\n|---|---|---|\n"
        "| Sensor readings | `datetime, machineID, volt, rotate, pressure, vibration` (hourly) | Yes |\n"
        "| Machine register | `machineID, model, age` (model is model1 to model4) | Yes |\n"
        "| Maintenance log | `datetime, machineID, comp` (comp1 to comp4), including replacements before the readings start | Yes |\n"
        "| Error log | `datetime, machineID, errorID` | Recommended. Without it, the model trained without error features is used |\n\n"
        "Or upload one **ready-made feature table** with `machineID` and the model's 32 input columns "
        "(the format of the notebook's `feature_table.csv`).\n\n"
        "Give at least 72 hours of readings per machine for full-strength trend features. Each row is scored "
        "for the 3-hour period it falls in.")
    st.caption("Sample files: real extracts for ten machines, 18 Dec 2015 to 1 Jan 2016, from the public dataset.")
    cols = st.columns(4)
    for col, (fname, label) in zip(cols, [("telemetry.csv", "Sensor readings"), ("machines.csv", "Machine register"),
                                         ("maintenance.csv", "Maintenance log"), ("errors.csv", "Error log")]):
        with col:
            st.download_button(label, (C.SAMPLE_DIR / fname).read_bytes(), file_name=f"sample_{fname}",
                               mime="text/csv", icon=":material/download:", width="stretch")

source = st.segmented_control("Data source", ["Upload files", "Use sample data"], default="Upload files")


@st.cache_data(show_spinner=False, max_entries=20)
def parse(name: str, data: bytes, _digest: str):
    return read_csv(name, data)


files = []
if source == "Use sample data":
    for fname in ("telemetry.csv", "machines.csv", "maintenance.csv", "errors.csv"):
        data = (C.SAMPLE_DIR / fname).read_bytes()
        files.append(parse(f"sample_{fname}", data, hashlib.md5(data).hexdigest()))
else:
    uploads = st.file_uploader("Drop CSV files here", type=["csv"], accept_multiple_files=True,
                               help="Sensor readings, machine register, maintenance log and (optionally) error log.")
    for u in uploads or []:
        data = u.getvalue()
        files.append(parse(u.name, data, hashlib.md5(data).hexdigest()))

if not files:
    ui.empty_state("No files yet", "Upload your CSV files above, or choose 'Use sample data' to try it.")
    ui.footer()
    st.stop()

ui.section("Files received")
st.dataframe(pd.DataFrame({
    "File": [f.name for f in files],
    "Recognised as": [KIND_LABELS.get(f.kind, "Not recognised") for f in files],
    "Usable rows": [0 if f.df is None else len(f.df) for f in files],
    "Status": ["Ready" if f.ok else "Problem" for f in files],
}), hide_index=True, width="stretch")

upload = validate_set(files, b.meta)
errs = [i for i in upload.issues if i.level == "error"]
warns = [i for i in upload.issues if i.level == "warning"]
infos = [i for i in upload.issues if i.level == "info"]
for i in errs:
    st.error(f"**{i.file}**: {i.message}" if i.file else i.message, icon=":material/error:")
for i in warns:
    st.warning(f"**{i.file}**: {i.message}" if i.file else i.message, icon=":material/warning:")
if infos:
    with st.expander(f"Notes ({len(infos)})"):
        for i in infos:
            st.write(f"**{i.file}**: {i.message}" if i.file else i.message)

sig = hashlib.md5("|".join(f.name + str(0 if f.df is None else len(f.df)) for f in files).encode()).hexdigest()
run = st.button("Run predictions", type="primary", disabled=not upload.ok, icon=":material/play_arrow:")
if not upload.ok:
    st.caption("Fix the problems above to run predictions.")
if run:
    with st.spinner("Building features and scoring ..."):
        try:
            st.session_state["pred"] = (sig, predict_upload(upload, b))
        except Exception as exc:  # shown to the user, never swallowed
            st.session_state.pop("pred", None)
            st.error(f"Prediction failed: {exc}")

stored = st.session_state.get("pred")
if not stored or stored[0] != sig:
    ui.footer()
    st.stop()
res = stored[1]
for i in res.issues:
    (st.warning if i.level == "warning" else st.info)(i.message)

st.divider()
latest = res.latest
counts = risk.level_counts(latest["level"])
as_of_txt = (f"Latest period: {ui.fmt_ts(latest['datetime'].max())}" if latest["datetime"].notna().all()
             else "Latest row per machine")
ui.page_header("Prediction results", f"{len(latest)} machines scored · {len(res.rows):,} three-hour periods · "
               f"model: {latest['model_used'].iloc[0].lower()}", as_of_txt)
k = st.columns(4)
with k[0]:
    ui.kpi("Machines scored", len(latest))
with k[1]:
    ui.kpi("High risk", counts["Red"], "Inspect within 24 h", level="Red")
with k[2]:
    ui.kpi("Medium risk", counts["Amber"], "Inspect at next stop", level="Amber")
with k[3]:
    ui.kpi("Low risk", counts["Green"], "Normal operation", level="Green")

st.write("")
left, right = st.columns([1, 1.4], gap="large")
with left:
    ui.section("Risk distribution", "Latest period per machine")
    st.plotly_chart(charts.level_bars(counts), width="stretch", config=components.PLOT_CFG)
    st.plotly_chart(charts.ranked_risk(latest, res.thresholds, clickable=False), width="stretch", config=components.PLOT_CFG)
with right:
    ui.section("Latest score per machine", "Machines needing attention are at the top.")
    tbl = pd.DataFrame({"Machine": latest["machineID"], "Level": latest["level"].map(ui.level_label),
                        "Risk (48 h)": latest["risk"] * 100, "Period": latest["datetime"],
                        "Action": latest["level"].map(C.RISK_ACTIONS)})
    st.dataframe(ui.style_levels(tbl), hide_index=True, width="stretch", height=min(38 * len(tbl) + 38, 460),
                 column_config={"Risk (48 h)": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100),
                                "Period": st.column_config.DatetimeColumn(format="DD MMM YYYY, HH:mm")})

d1, d2, d3 = st.columns(3)
with d1:
    st.download_button("Latest scores (CSV)", reporting.to_csv_bytes(reporting.risk_table(latest)),
                       file_name="latest_risk_by_machine.csv", mime="text/csv", icon=":material/download:", width="stretch")
with d2:
    full = res.rows[[c for c in OUTPUT_COLUMNS if c in res.rows.columns]]
    st.download_button("All scored periods (CSV)", reporting.to_csv_bytes(full), file_name="all_predictions.csv",
                       mime="text/csv", icon=":material/download:", width="stretch")
with d3:
    mach = upload.tables.get("machines")
    st.download_button("Printable report (HTML)",
                       reporting.fleet_html_report(latest, as_of_txt, b.meta, "Uploaded data", res.variant, mach),
                       file_name="risk_report.html", mime="text/html", icon=":material/description:", width="stretch")

st.write("")
ui.section("Look at one machine")
mid = st.selectbox("Machine", latest["machineID"].tolist(),
                   format_func=lambda i: f"Machine {i}  ·  " + ui.level_label(latest.set_index('machineID').loc[i, 'level']))
mrows = res.rows[res.rows["machineID"] == mid]
row = latest[latest["machineID"] == mid].iloc[0]
if mrows["datetime"].notna().all() and len(mrows) > 1:
    maint = upload.tables.get("maintenance", pd.DataFrame(columns=["machineID", "datetime", "comp"]))
    mwin = maint[(maint["machineID"] == mid) & (maint["datetime"] >= mrows["datetime"].min())]
    nofail = pd.DataFrame(columns=["machineID", "datetime", "failure"])
    st.plotly_chart(charts.machine_risk_trend(mrows, res.thresholds, nofail, mwin), width="stretch",
                    config=components.PLOT_CFG)
components.explanation(b, row, row["level"], res.variant, key=f"u{mid}")
ui.footer()

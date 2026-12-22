"""Explainability: what the model relies on overall, and for one machine."""
import streamlit as st

from app import components, state, ui
from pdm import charts, explain

state.as_of_control()
t = state.as_of()
b = state.bundle()
meta = b.meta
ref = state.reference()
snap = state.fleet_snapshot(t)

ui.page_header("Explainability", "What the model relies on, how well it performs, and why a machine gets its score.",
               f"As of {ui.fmt_ts(t)}")

m = meta["metrics"]
pt = meta["thresholds"]["full"]
k = st.columns(4)
with k[0]:
    ui.kpi("PR-AUC, hold-out", f"{m['full']['pr_auc']:.4f}", f"Random guessing: {meta['test_positive_rate']:.3f}")
with k[1]:
    ui.kpi("Without error log", f"{m['sensors_only']['pr_auc']:.4f}", "PR-AUC, same hold-out months")
with k[2]:
    ui.kpi("Caught at Amber line", f"{pt['amber_point']['recall']:.1%}",
           f"of pre-failure periods, {pt['amber_point']['precision']:.0%} of flags genuine")
with k[3]:
    ui.kpi("Caught at Red line", f"{pt['red_point']['recall']:.1%}",
           f"of pre-failure periods, {pt['red_point']['precision']:.0%} of flags genuine")
st.caption("Measured on 1 Oct to 31 Dec 2015 (73,900 machine periods), which the model never saw in training. "
           "Precision and recall count 3-hour machine periods, not individual failures. The data is public and "
           "cleaner than a real plant's, so real-world scores will be lower.")

st.write("")
a, c = st.columns(2, gap="large")
with a:
    ui.section("What the model relies on", "Drop in PR-AUC when one group of inputs is randomly shuffled "
               "(permutation importance, hold-out months). Bigger drop = more reliance.")
    st.plotly_chart(charts.importance_bars(explain.global_importance(b, "groups")), width="stretch",
                    config=components.PLOT_CFG)
with c:
    ui.section("Precision against recall", "Every possible alert line. The dots are the Amber and Red lines "
               "this system uses; moving a line trades missed failures for false alarms.")
    st.plotly_chart(charts.pr_curve(ref["label"], ref["risk"], {"Amber": pt["amber_point"], "Red": pt["red_point"]}),
                    width="stretch", config=components.PLOT_CFG)

ui.notice("<b>Reading this.</b> Time since each component was last replaced is the strongest signal: failures "
          "in this data follow wear cycles. Rotation trends and recent errors come next. Groups overlap (for "
          "example, rotation drops and errors often appear together), so the drops do not add up to a total.")

with st.expander("Individual inputs (top 15)"):
    st.plotly_chart(charts.importance_bars(explain.global_importance(b, "features"), "label", top=15),
                    width="stretch", config=components.PLOT_CFG)

st.write("")
ui.section("Why does a machine have its score?")
ids = snap["machineID"].tolist()
mid = st.selectbox("Machine (highest risk first)", ids,
                   format_func=lambda i: f"Machine {i}  ·  " + ui.level_label(snap.set_index('machineID').loc[i, 'level'])
                   + f"  ·  {snap.set_index('machineID').loc[i, 'risk']:.1%}")
row = snap[snap["machineID"] == mid].iloc[0]
components.explanation(b, row, row["level"], key=f"e{mid}")

with st.expander("How the per-machine explanation works"):
    st.markdown(
        "For the selected machine, each group of inputs is replaced in turn by its **typical value**, the median "
        "of healthy periods in the training months, and the model scores the machine again. The difference from "
        "the real score is that group's effect.\n\n"
        "- It uses the trained model itself, so it reflects what the model actually does.\n"
        "- It shows what the score **depends on**, not what physically causes a failure.\n"
        "- When two groups move together, each can look smaller on its own than their combined effect.")

ui.footer()

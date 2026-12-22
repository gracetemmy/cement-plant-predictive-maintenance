"""About: data, method, scope and limitations."""
import streamlit as st

from app import state, ui

meta = state.bundle().meta
th = meta["thresholds"]["full"]

ui.page_header("About the model", "How the scores are made, and where they should not be trusted.",
               f"Model built {meta['built_at']}")

st.markdown(f"""
#### What it does
Every 3 hours, each machine gets a score: the model's estimate that it fails within the next
**{meta['horizon_hours']} hours**. Scores turn into three levels with owners and response times, following the
project's escalation workflow.

| Level | Rule | Action |
|---|---|---|
| ▲ Red | score ≥ {th['red']:.1%} | Inspect within 24 hours; maintenance manager owns it; root cause analysis required |
| ● Amber | score ≥ {th['amber']:.1%} | Inspect at the next planned stop; shift supervisor owns it |
| ✓ Green | below Amber | Normal monitoring |

**How the lines were set.** Amber is the threshold where at least
{meta['threshold_rule']['amber_min_precision']:.0%} of alerts were genuine on the hold-out months, the
operating point used in the original analysis. Red is the stricter point where at least
{meta['threshold_rule']['red_min_precision']:.0%} were genuine. Both are operating decisions. They were chosen
on the same months used to report performance, so performance at these exact lines is slightly optimistic.
A plant would set its own lines with the maintenance crew.

#### The model
- **Type:** {meta['model_type']} (scikit-learn {meta['sklearn_version']}), settings unchanged from the original
  notebook: `max_iter=300, learning_rate=0.08, class_weight="balanced", random_state=42`.
- **Inputs:** 32 features per machine per 3 hours. These are averaged sensor readings (voltage, rotation, pressure,
  vibration), their 24 h and 72 h trends and drift, error counts over the last 3, 24 and 48 hours, hours since
  each component was replaced, and machine age and model.
- **Training:** January to September 2015 ({meta['train_rows']:,} periods). **Testing:** October to December 2015
  ({meta['test_rows']:,} periods), never seen in training.
- **Hold-out PR-AUC:** {meta['metrics']['full']['pr_auc']:.4f} with all inputs, and
  {meta['metrics']['sensors_only']['pr_auc']:.4f} without error-log inputs. Random guessing scores
  {meta['test_positive_rate']:.3f}.
- The app loads saved model files and never retrains. `scripts/build_artifacts.py` rebuilds them and checks
  they still match the notebook's scores.

#### Data
A public predictive maintenance dataset (the Microsoft Azure Predictive Maintenance data on Kaggle): 100
machines, hourly sensor readings for 2015, plus error, maintenance and failure logs. Its shape matches what a
plant records in its control system historian and maintenance management system. **No Dangote Cement data was
used.**

#### Limitations
- The data is simulated and much cleaner than real plant data. Real scores will be lower, and the model must
  be retrained on a plant's own records before use.
- Precision and recall count 3-hour periods, not individual failures.
- Each 3-hour period is labelled by its start time, so its features include readings up to two hours later.
  Real warning time may be slightly shorter than stated.
- The telemetry ends at 06:00 on 1 Jan 2016, so the final 3-hour period holds a single reading and its
  scores are noisier. The app opens on the last complete period.
- About 2% of failures had no error logged in the 48 hours before. Routine inspection stays in place.
- Component age is the strongest input, because failures in this data follow wear cycles. Plants with poor
  replacement records will see weaker results.
- Kilns are out of scope: they fail mainly through heat and refractory damage, which needs other sensors.

#### Credits
Dangote Cement (DCP) Challenge entry, Track 2: Predictive Maintenance & Reliability Early-Warning System.
Entered as a team; analysis, modelling, documentation and this application by
[@gracetemmy](https://github.com/gracetemmy). This is not an official Dangote Cement product.
""")
ui.footer()

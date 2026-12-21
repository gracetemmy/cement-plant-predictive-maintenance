# Cement Plant Predictive Maintenance

**An early-warning system that flags equipment likely to fail within 48 hours, so maintenance teams can plan a stop instead of reacting to a breakdown.**

> **Dangote Cement (DCP) Challenge entry, Track 2: Predictive Maintenance & Reliability Early-Warning System.**
> This was entered as a team, as the challenge required. **I ([@gracetemmy](https://github.com/gracetemmy)) carried out the analysis, modelling and documentation.**
>
> This is a competition entry, not an official Dangote Cement project. No Dangote Cement data was provided or used.

![Rotation speed on a machine that failed, compared with one saved by a timely replacement](docs/figures/fig_drift_vs_healthy.png)

*Same sensor, same 60 days. Machine 1 (top) declined and failed. Machine 6 (bottom) showed a similar decline, but the part was replaced in time.*

## The problem

Crushers and raw mills wear out gradually, but fixed schedules and simple threshold alarms often miss the signs. Parts get replaced when they are still healthy, while others break before their turn comes.

This project uses the kind of data a plant already records (sensor readings, error logs and maintenance history) to answer one question: **which machine needs attention in the next two days?** The proposal is scoped to the primary crushers and raw mills at the Obajana plant, and needs no new sensors.

## Key results

The model was trained on January to September and tested on October to December, so it was always judged on a period it had not seen.

| Approach | Precision | Recall |
|---|---|---|
| Simple alarm (24-hour average rotation below 400) | 29.9% | 32.7% |
| Model, at about the same precision | 30% | **99.9%** |
| Model, at about the same recall | **98.7%** | 33% |

- **PR-AUC is 0.958**, against 0.036 for random guessing.
- **Using no error-log features, it still scores 0.897**, so it does not depend on perfect error logging.

Precision and recall are measured on 3-hour machine periods, not on individual failures.

### How much warning is realistic?

| Warning window | Recall at 50% precision |
|---|---|
| 24 hours | 100.0% |
| **48 hours (recommended)** | **99.8%** |
| 72 hours | 90.7% |
| 7 days | 43.4% |

Two days gives a crew time to plan with almost no loss in detection. A week's notice is not reliable with these signals.

## What the data showed

- **Maintenance effort does not match risk.** Each component gets about a quarter of replacements, yet component 2 causes 34% of failures and component 3 only 17%.
- **Some replacements look unnecessary.** Component 3 was replaced 553 times on two machine models where it never failed.
- **Machines give warning signs.** Errors were 7.6 times more frequent in the 48 hours before a failure, and 98% of failures had at least one error in that time.
- **A recovered reading does not mean a recovered part.** One machine's rotation returned to normal, then the part failed three days later.

![Share of failures compared with share of replacements for each component](docs/figures/fig_failures_vs_replacements.png)

## How it works

1. **Explore:** compare failures with replacements, machine age, machine model and error history.
2. **Build features:** turn hourly readings into 3-hour blocks with 24- and 72-hour trends, recent error counts, time since each part was replaced, and machine age and model.
3. **Label:** mark the 48 hours before each failure as the warning period.
4. **Model:** train a gradient boosting classifier (scikit-learn), weighted because only about 4% of periods come before a failure.
5. **Act:** turn risk into green, amber and red alerts, each with an owner and a response time.

The system recommends; the engineer decides. A red alert triggers an inspection, not a shutdown. See the [escalation workflow](docs/escalation_workflow.md).

## Data

A public predictive maintenance dataset, widely available on Kaggle as the Microsoft Azure Predictive Maintenance dataset. It covers 100 machines over 2015.

| File | Rows | Contents |
|---|---|---|
| `PdM_telemetry.csv` | 876,100 | Hourly voltage, rotation, pressure and vibration |
| `PdM_errors.csv` | 3,919 | Error events |
| `PdM_maint.csv` | 3,286 | Component replacements |
| `PdM_failures.csv` | 761 | Component failures |
| `PdM_machines.csv` | 100 | Machine model and age |

## Limitations

- **Real results would be lower.** The data is simulated and much cleaner than real plant data. The model would need retraining on a plant's own records.
- **Each 3-hour block is labelled by its start time**, so its features can include readings from up to two hours later. Real warning time could be slightly shorter than stated.
- **Not every failure can be predicted.** About 2% had no error beforehand, so routine inspections stay in the plan.
- **Kilns are not covered.** They mostly fail through heat and refractory damage, which needs different sensor data.

The full list is in the [assumptions and limitations statement](docs/assumptions_statement.md).

## Repository guide

```text
├── analysis/
│   ├── data preprocessing.ipynb   Exploration and feature building
│   ├── modelling.ipynb            Baseline, model and warning-window test
│   ├── PdM_*.csv                  Source data
│   └── features_results.csv       Warning-window results
├── docs/
│   ├── findings.md                Full analysis and reasoning
│   ├── assumptions_statement.md   Assumptions and data limitations
│   ├── escalation_workflow.md     Alert levels, owners and response times
│   └── figures/
└── requirements.txt
```

## Run it yourself

```bash
git clone https://github.com/gracetemmy/cement-plant-predictive-maintenance.git
cd cement-plant-predictive-maintenance
pip install -r requirements.txt
cd analysis
jupyter notebook
```

1. Run `data preprocessing.ipynb` first. It creates `feature_table.csv`, which is too large to store on GitHub.
2. Then run `modelling.ipynb`.

**On Linux:** the first notebook loads some files as `PDM_*.csv`, while the files are named `PdM_*.csv`. File names are case-sensitive there, so run this inside `analysis/` first:

```bash
for f in PdM_*.csv; do ln -s "$f" "PDM_${f#PdM_}"; done
```

## Tools

Python, pandas, NumPy, scikit-learn, Matplotlib and Jupyter

# Cement Plant Predictive Maintenance

**[▶ Open the live app](https://gracetemmy-cement-plant-predictive-mainten-streamlit-app-texlsa.streamlit.app/)**

**An early-warning system that flags equipment likely to fail within 48 hours, so maintenance teams can plan a stop instead of reacting to a breakdown.** It includes the original analysis and a working web application that maintenance engineers can use without writing any code.

> **Dangote Cement (DCP) Challenge entry, Track 2: Predictive Maintenance & Reliability Early-Warning System.**
> This was entered as a team, as the challenge required. **I ([@gracetemmy](https://github.com/gracetemmy)) carried out the analysis, modelling and documentation, and built the application.**
>
> This is a competition entry, not an official Dangote Cement project. No Dangote Cement data was provided or used.

![Fleet overview page of the application](docs/figures/app_overview.png)

## The application

A Streamlit app built on the trained model from the analysis notebooks.

| Page | What it does |
|---|---|
| **Fleet overview** | Machines at high (Red), medium (Amber) and low (Green) risk, every machine's score, the 30-day trend, recent failures and replacements |
| **Early warning** | Machines needing inspection within 24 hours, open alerts, and a hindsight check of whether past warnings came true |
| **Machine monitor** | One machine's risk history, sensor readings against their normal range, component ages, recent events, and why it has its score |
| **Run predictions** | Upload CSV files, have them validated, score them with the saved model, and download the results |
| **Explainability** | What the model relies on overall (permutation importance), its precision–recall trade-off, and per-machine explanations |
| **Reports** | A printable fleet report (HTML) and CSV exports: risk summary, attention list, all machines, open alerts, one machine's history |

**Replay mode.** The monitoring pages replay October to December 2015, months the model never saw in training. Pick any 3-hour moment in the sidebar to see the fleet as the system saw it then. Every number comes from the data and the saved model; nothing is hard-coded.

**Risk levels** follow the project's [escalation workflow](docs/escalation_workflow.md):

| Level | Rule | Action |
|---|---|---|
| ▲ Red | score ≥ 51.0% | Inspect within 24 hours; root cause analysis required |
| ● Amber | score ≥ 3.4% | Inspect at the next planned stop |
| ✓ Green | below Amber | Normal monitoring |

Amber is the notebook's operating point, where at least 50% of alerts were genuine on the test months. Red is the stricter point, where at least 80% were. An alert stays open until a maintenance record closes it, even if the score drops, because a recovered reading does not mean a recovered part.

A score is the model's estimate that a machine fails within 48 hours. It is not a guarantee: the system recommends, and the engineer decides.

![Machine monitor page of the application](docs/figures/app_machine_monitor.png)

### Run the app locally

Requires Python 3.11 or later.

```bash
git clone https://github.com/gracetemmy/cement-plant-predictive-maintenance.git
cd cement-plant-predictive-maintenance
pip install -r requirements.txt
streamlit run streamlit_app.py
```

The app opens at http://localhost:8501. To try predictions, go to **Run predictions** and choose **Use sample data**, or download the sample files from **File formats and sample data**.

### Upload format

Upload these CSV files together. Column names are not case-sensitive, and extra columns are ignored.

| File | Columns | Needed? |
|---|---|---|
| Sensor readings | `datetime, machineID, volt, rotate, pressure, vibration` (hourly) | Yes |
| Machine register | `machineID, model, age` (model is `model1` to `model4`) | Yes |
| Maintenance log | `datetime, machineID, comp` (`comp1` to `comp4`), including replacements before the readings start | Yes |
| Error log | `datetime, machineID, errorID` | Recommended |

The app recognises each file from its columns, then checks dates, numbers, duplicates, unknown machine models and missing history. It explains every row it drops. Without an error log, it switches to the model trained without error features. You can also upload one ready-made feature table in the format of the notebook's `feature_table.csv`.

Uploaded data goes through the same feature steps as the notebook (3-hour averages, 24 h and 72 h trends, error counts and component ages), and columns reach the model in training order.

### Deploy to Streamlit Community Cloud

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub.
2. Click **Create app**, then **Deploy a public app from GitHub**.
3. Repository: `gracetemmy/cement-plant-predictive-maintenance`. Branch: `main`. Main file path: `streamlit_app.py`.
4. Open **Advanced settings** and choose **Python 3.12** (scikit-learn 1.8 needs 3.11 or later).
5. Optionally set a custom subdomain, then click **Deploy**.

The model files are already in the repository, so the app loads them and never retrains. The first start takes a minute or two while the packages install.

### Project structure

```text
├── streamlit_app.py        App entry point and navigation
├── app/                    Interface
│   ├── views/              One file per page
│   ├── components.py       Shared dashboard blocks (explanations)
│   ├── state.py            Cached loading and the replay-time selector
│   └── ui.py               Styling, headers, KPI tiles, badges
├── pdm/                    Core logic, no Streamlit code
│   ├── config.py           Paths, features, risk levels
│   ├── features.py         Feature engineering, copied from the notebook
│   ├── validation.py       Reading and checking uploads
│   ├── model.py            Loading the saved models and scoring
│   ├── prediction.py       Upload → features → model → risk levels
│   ├── risk.py             Levels, fleet snapshots, latched alerts
│   ├── explain.py          Global importance and per-machine explanations
│   ├── charts.py           Plotly figures
│   └── reporting.py        CSV and HTML reports
├── scripts/build_artifacts.py   Trains once and saves models, metadata, reference scores and samples
├── models/                 Saved models and metadata.json (features, thresholds, metrics)
├── data/                   Hold-out scores and sample upload files
├── tests/                  Automated tests
├── analysis/               Original notebooks and source data
└── docs/                   Findings, assumptions, escalation workflow, figures
```

### How the model was carried over

- `scripts/build_artifacts.py` rebuilds the notebook's feature table from the raw CSVs, retrains the notebook's `HistGradientBoostingClassifier` with identical settings, and **stops if the score differs from the notebook's** (PR-AUC 0.958596).
- The rebuilt feature table was checked against the notebook's own `feature_table.csv`: same 292,000 rows, same 35 columns, differences below 1e-13.
- Nothing about the method was changed. Two things were added: risk thresholds stored with the model, and per-machine explanations.

### Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The 41 tests cover the list below. One of them compares against the notebook's own `feature_table.csv`; it runs when `NOTEBOOK_FEATURE_TABLE` points to that file and is skipped otherwise.


- loading the model and its feature order
- the saved model reproducing the notebook's score
- feature engineering matching the stored reference rows
- validation of empty, Excel, malformed and incomplete files
- end-to-end predictions from raw CSVs matching the reference scores
- the error-log fallback
- report contents
- alert latching
- every page of the app opening without errors

## The analysis

### The problem

Crushers and raw mills wear out gradually, but fixed schedules and simple threshold alarms often miss the signs. Parts get replaced when they are still healthy, while others break before their turn comes.

This project uses the kind of data a plant already records (sensor readings, error logs and maintenance history) to answer one question: **which machine needs attention in the next two days?** The proposal is scoped to the primary crushers and raw mills at the Obajana plant, and needs no new sensors.

### Key results

The model was trained on January to September and tested on October to December, so it was always judged on a period it had not seen.

| Approach | Precision | Recall |
|---|---|---|
| Simple alarm (24-hour average rotation below 400) | 29.9% | 32.7% |
| Model, at about the same precision | 30% | **99.9%** |
| Model, at about the same recall | **98.7%** | 33% |

- **PR-AUC is 0.958**, against 0.036 for random guessing.
- **Without error-log features, it still scores 0.897**, so it does not depend on perfect error logging.

Precision and recall are measured on 3-hour machine periods, not on individual failures.

| Warning window | Recall at 50% precision |
|---|---|
| 24 hours | 100.0% |
| **48 hours (recommended)** | **99.8%** |
| 72 hours | 90.7% |
| 7 days | 43.4% |

Two days gives a crew time to plan with almost no loss in detection. A week's notice is not reliable with these signals.

### What the data showed

- **Maintenance effort does not match risk.** Each component gets about a quarter of replacements, yet component 2 causes 34% of failures and component 3 only 17%.
- **Some replacements look unnecessary.** Component 3 was replaced 553 times on two machine models where it never failed.
- **Machines give warning signs.** Errors were 7.6 times more frequent in the 48 hours before a failure, and 98% of failures had at least one error in that time.
- **A recovered reading does not mean a recovered part.** One machine's rotation returned to normal, then the part failed three days later.
- **Time since a part was replaced matters most.** Permutation importance on the test months shows component age as the strongest input, ahead of rotation trends and recent errors.

![Rotation speed on a machine that failed, compared with one saved by a timely replacement](docs/figures/fig_drift_vs_healthy.png)

*Same sensor, same 60 days. Machine 1 (top) declined and failed. Machine 6 (bottom) showed a similar decline, but the part was replaced in time.*

### Data

A public predictive maintenance dataset, widely available on Kaggle as the Microsoft Azure Predictive Maintenance dataset. It covers 100 machines over 2015.

| File | Rows | Contents |
|---|---|---|
| `PdM_telemetry.csv` | 876,100 | Hourly voltage, rotation, pressure and vibration |
| `PdM_errors.csv` | 3,919 | Error events |
| `PdM_maint.csv` | 3,286 | Component replacements |
| `PdM_failures.csv` | 761 | Component failures |
| `PdM_machines.csv` | 100 | Machine model and age |

### Limitations

- **Real results would be lower.** The data is simulated and much cleaner than real plant data. The model would need retraining on a plant's own records.
- **Each 3-hour block is labelled by its start time**, so its features can include readings from up to two hours later. Real warning time could be slightly shorter than stated.
- **Not every failure can be predicted.** About 2% had no error beforehand, so routine inspections stay in the plan.
- **The risk lines were chosen on the test months**, so performance at those exact lines is slightly optimistic.
- **Kilns are not covered.** They mostly fail through heat and refractory damage, which needs different sensor data.

The full list is in the [assumptions and limitations statement](docs/assumptions_statement.md). The full reasoning is in [findings](docs/findings.md).

### Rerun the notebooks

```bash
pip install -r requirements-dev.txt
cd analysis
jupyter notebook
```

Run `data preprocessing.ipynb` first. It creates `feature_table.csv`, which is too large to store on GitHub. Then run `modelling.ipynb`. On Linux, the first notebook loads some files as `PDM_*.csv`, so run this inside `analysis/` first: `for f in PdM_*.csv; do ln -s "$f" "PDM_${f#PdM_}"; done`

## Tools

Python, pandas, NumPy, scikit-learn, Streamlit, Plotly, pytest and Jupyter

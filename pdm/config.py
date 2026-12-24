"""Application configuration: paths, feature definitions and display settings.

Feature names and the training set-up mirror ``analysis/data preprocessing.ipynb``
and ``analysis/modelling.ipynb``. Risk thresholds are not hard-coded here: they
are chosen when the model is built and stored in ``models/metadata.json``.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANALYSIS_DIR = ROOT / "analysis"
MODELS_DIR = ROOT / "models"
REFERENCE_DIR = ROOT / "data" / "reference"
SAMPLE_DIR = ROOT / "data" / "sample_upload"

MODEL_FULL_PATH = MODELS_DIR / "model_full.joblib"
MODEL_SENSORS_PATH = MODELS_DIR / "model_sensors_only.joblib"
METADATA_PATH = MODELS_DIR / "metadata.json"
REFERENCE_SCORES_PATH = REFERENCE_DIR / "holdout_scores.parquet"

# --- Settings carried over from the notebooks -------------------------------
SENSORS = ["volt", "rotate", "pressure", "vibration"]
COMPONENTS = ["comp1", "comp2", "comp3", "comp4"]
MACHINE_MODELS = ["model1", "model2", "model3", "model4"]

RESAMPLE_RULE = "3h"          # telemetry is averaged into 3-hour blocks
WINDOW_24H = 8                # 8 blocks x 3 h = 24 h
WINDOW_48H = 16               # 16 blocks x 3 h = 48 h
WINDOW_72H = 24               # 24 blocks x 3 h = 72 h
HORIZON_HOURS = 48            # label: a failure happens within the next 48 h
TRAIN_CUTOFF = "2015-10-01"   # train before, evaluate on and after

MODEL_PARAMS = dict(max_iter=300, learning_rate=0.08,
                    class_weight="balanced", random_state=42)

# Exact column order of the notebook's feature table (minus identifiers/label).
FEATURE_COLUMNS = (
    SENSORS
    + [f"{s}_{k}" for s in SENSORS for k in ("mean_24h", "std_24h", "mean_72h", "drift")]
    + ["error_count", "errors_24h", "errors_48h"]
    + [f"age_{c}" for c in COMPONENTS]
    + ["age"]
    + [f"model_{m}" for m in MACHINE_MODELS]
)
# The notebook interleaves sensor columns as volt_mean_24h, volt_std_24h, ...
# The list above reproduces that order; tests assert it against the real table.
ERROR_FEATURES = ["error_count", "errors_24h", "errors_48h"]
SENSOR_ONLY_FEATURES = [c for c in FEATURE_COLUMNS if not c.startswith("error")]

# Features grouped the way a maintenance engineer thinks about them. Used for
# explanations: each group is switched to "typical" values together.
FEATURE_GROUPS: dict[str, list[str]] = {
    "Rotation speed": ["rotate", "rotate_mean_24h", "rotate_std_24h", "rotate_mean_72h", "rotate_drift"],
    "Voltage": ["volt", "volt_mean_24h", "volt_std_24h", "volt_mean_72h", "volt_drift"],
    "Pressure": ["pressure", "pressure_mean_24h", "pressure_std_24h", "pressure_mean_72h", "pressure_drift"],
    "Vibration": ["vibration", "vibration_mean_24h", "vibration_std_24h", "vibration_mean_72h", "vibration_drift"],
    "Error activity": ERROR_FEATURES,
    "Component age": [f"age_{c}" for c in COMPONENTS],
    "Machine age": ["age"],
}

FEATURE_LABELS = {
    "volt": "Voltage (3 h avg)", "rotate": "Rotation (3 h avg)",
    "pressure": "Pressure (3 h avg)", "vibration": "Vibration (3 h avg)",
    "error_count": "Errors in last 3 h", "errors_24h": "Errors in last 24 h",
    "errors_48h": "Errors in last 48 h", "age": "Machine age (years)",
}
for _s in SENSORS:
    _n = _s.capitalize()
    FEATURE_LABELS[f"{_s}_mean_24h"] = f"{_n} 24 h mean"
    FEATURE_LABELS[f"{_s}_std_24h"] = f"{_n} 24 h variability"
    FEATURE_LABELS[f"{_s}_mean_72h"] = f"{_n} 72 h mean"
    FEATURE_LABELS[f"{_s}_drift"] = f"{_n} drift (24 h vs 72 h)"
for _c in COMPONENTS:
    FEATURE_LABELS[f"age_{_c}"] = f"Hours since {_c} replaced"
for _m in MACHINE_MODELS:
    FEATURE_LABELS[f"model_{_m}"] = f"Machine is {_m}"

# --- Risk levels (names follow docs/escalation_workflow.md) ------------------
RISK_LEVELS = ["Red", "Amber", "Green"]
RISK_COLORS = {"Red": "#dc3c3d", "Amber": "#fbb315", "Green": "#0aac23"}
RISK_TEXT_ON = {"Red": "#ffffff", "Amber": "#0b0b0b", "Green": "#ffffff"}
RISK_ICONS = {"Red": "▲", "Amber": "●", "Green": "✓"}
RISK_ACTIONS = {
    "Red": "Inspect within 24 hours. Maintenance manager owns it; root cause analysis required.",
    "Amber": "Book an inspection at the next planned stop. Shift supervisor owns it.",
    "Green": "No action. Normal monitoring continues.",
}

# --- Chart chrome (warm cream theme) -----------------------------------------
SURFACE = "#FAF6EE"           # page background (cream)
CARD = "#FFFDF8"              # cards, hover labels
INK = "#1F1B16"
INK_2 = "#6B6256"
GRID = "#ECE4D4"
AXIS = "#CBBFA8"
SERIES_1 = "#257de0"
SERIES_2 = "#f47230"
NEUTRAL = "#9a8f7e"
# Sequential blue ramp (light = low, dark = high) for the risk heatmap.
SEQ_BLUE = ["#f3efe6", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

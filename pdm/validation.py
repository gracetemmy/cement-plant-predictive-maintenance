"""Read, recognise and check uploaded CSV files.

Every problem becomes an ``Issue`` with a plain-language message. Errors stop
scoring; warnings explain rows that were dropped or results to treat with care.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

import pandas as pd

from . import config as C

SCHEMAS: dict[str, list[str]] = {
    "telemetry": ["datetime", "machineID", *C.SENSORS],
    "errors": ["datetime", "machineID", "errorID"],
    "maintenance": ["datetime", "machineID", "comp"],
    "machines": ["machineID", "model", "age"],
    "failures": ["datetime", "machineID", "failure"],
    "features": ["machineID", *C.FEATURE_COLUMNS],
}
KIND_LABELS = {
    "telemetry": "Sensor readings", "errors": "Error log", "maintenance": "Maintenance log",
    "machines": "Machine register", "failures": "Failure log", "features": "Ready-made feature table",
}
ALIASES = {
    "machineid": "machineID", "machine_id": "machineID", "machine": "machineID",
    "datetime": "datetime", "timestamp": "datetime", "date_time": "datetime", "time": "datetime",
    "errorid": "errorID", "error_id": "errorID", "error": "errorID",
    "comp": "comp", "component": "comp", "failure": "failure",
    "model": "model", "age": "age", "label": "label",
}
_CANON = {c.lower(): c for c in C.FEATURE_COLUMNS}


@dataclass
class Issue:
    level: str      # "error" | "warning" | "info"
    file: str
    message: str


@dataclass
class ParsedFile:
    name: str
    kind: str | None
    df: pd.DataFrame | None
    issues: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.df is not None and not any(i.level == "error" for i in self.issues)


@dataclass
class UploadSet:
    tables: dict[str, pd.DataFrame]
    issues: list[Issue]
    variant: str = "full"          # "full" or "sensors_only"
    mode: str = "raw"              # "raw" or "features"

    @property
    def ok(self) -> bool:
        return not any(i.level == "error" for i in self.issues)


def _normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename = {}
    for col in df.columns:
        key = re.sub(r"\s+", "_", str(col).strip().strip('"').strip("'")).lower()
        rename[col] = ALIASES.get(key, _CANON.get(key, key))
    return df.rename(columns=rename)


def detect_kind(columns) -> str | None:
    cols = set(columns)
    if "volt_mean_24h" in cols or "age_comp1" in cols:
        return "features"
    for kind in ("telemetry", "errors", "maintenance", "failures", "machines"):
        if set(SCHEMAS[kind]) <= cols:
            return kind
    return None


def _closest_kind(columns) -> tuple[str, list[str]]:
    cols = set(columns)
    best = max(SCHEMAS, key=lambda k: len(cols & set(SCHEMAS[k])) / len(SCHEMAS[k]))
    return best, [c for c in SCHEMAS[best] if c not in cols]


def read_csv(name: str, data: bytes) -> ParsedFile:
    """Parse bytes into a DataFrame, recognise the file type and clean it."""
    pf = ParsedFile(name, None, None)
    if not data:
        pf.issues.append(Issue("error", name, "The file is empty."))
        return pf
    if data[:2] == b"PK":
        pf.issues.append(Issue("error", name, "This looks like an Excel workbook. Save it as CSV and upload again."))
        return pf
    df = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(data), encoding=enc, low_memory=False)
            break
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            pf.issues.append(Issue("error", name, "The file has no columns or rows."))
            return pf
        except pd.errors.ParserError as exc:
            pf.issues.append(Issue("error", name, f"Could not read this as CSV: {str(exc).splitlines()[0]}"))
            return pf
    if df is None:
        pf.issues.append(Issue("error", name, "Could not decode the file text. Save it as UTF-8 CSV."))
        return pf
    if df.empty:
        pf.issues.append(Issue("error", name, "The file has a header row but no data rows."))
        return pf

    df = _normalise_columns(df)
    kind = detect_kind(df.columns)
    if kind is None:
        best, missing = _closest_kind(df.columns)
        pf.issues.append(Issue(
            "error", name,
            f"Could not tell what this file contains. It looks closest to a {KIND_LABELS[best].lower()} "
            f"but is missing: {', '.join(missing)}. Expected columns are listed under 'File formats'."))
        return pf
    if kind == "features":
        missing = [c for c in SCHEMAS["features"] if c not in df.columns]
        if missing:
            pf.issues.append(Issue("error", name, "Feature table is missing columns: " + ", ".join(missing)))
            pf.kind = kind
            return pf
    pf.kind = kind
    extra = [c for c in df.columns if c not in SCHEMAS[kind] + ["datetime", "label"]]
    if extra:
        pf.issues.append(Issue("info", name, f"Ignored extra columns: {', '.join(map(str, extra[:8]))}"
                                             + (" ..." if len(extra) > 8 else "")))
    pf.df = _clean(kind, df, name, pf.issues)
    return pf


def _drop_bad(df, mask, name, issues, what):
    n = int(mask.sum())
    if n:
        sample = ", ".join(str(i + 2) for i in df.index[mask][:5])
        issues.append(Issue("warning", name, f"Removed {n:,} row(s) with {what} (e.g. CSV line {sample})."))
    return df[~mask]


def _clean(kind: str, df: pd.DataFrame, name: str, issues: list[Issue]) -> pd.DataFrame | None:
    keep = SCHEMAS[kind] + (["datetime"] if kind == "features" and "datetime" in df.columns else [])
    df = df[[c for c in keep if c in df.columns]].copy()
    n0 = len(df)

    mid = pd.to_numeric(df["machineID"], errors="coerce")
    bad = mid.isna() | (mid % 1 != 0)
    df["machineID"] = mid
    df = _drop_bad(df, bad, name, issues, "a missing or non-whole machine ID")

    if "datetime" in df.columns:
        dt = pd.to_datetime(df["datetime"], errors="coerce", format="mixed")
        df["datetime"] = dt
        df = _drop_bad(df, dt.isna(), name, issues, "a date/time that could not be read")

    if kind == "telemetry":
        for s in C.SENSORS:
            df[s] = pd.to_numeric(df[s], errors="coerce")
        df = _drop_bad(df, df[C.SENSORS].isna().any(axis=1), name, issues, "missing or non-numeric sensor values")
        dup = df.duplicated(["machineID", "datetime"], keep="first")
        df = _drop_bad(df, dup, name, issues, "a repeated machine and timestamp")
    elif kind == "maintenance":
        df["comp"] = df["comp"].astype(str).str.strip().str.lower()
        bad = ~df["comp"].isin(C.COMPONENTS)
        if bad.any():
            vals = ", ".join(sorted(df.loc[bad, "comp"].unique())[:5])
            issues.append(Issue("warning", name, f"Unknown component names ignored ({vals}). Expected comp1 to comp4."))
        df = df[~bad]
    elif kind == "errors":
        df = _drop_bad(df, df["errorID"].isna(), name, issues, "no error code")
    elif kind == "machines":
        df["model"] = df["model"].astype(str).str.strip().str.lower()
        df["age"] = pd.to_numeric(df["age"], errors="coerce")
        bad_model = ~df["model"].isin(C.MACHINE_MODELS)
        if bad_model.any():
            ids = ", ".join(str(int(i)) for i in df.loc[bad_model, "machineID"].head(5))
            issues.append(Issue("warning", name, f"Machines with a model the system was not trained on "
                                                 f"cannot be scored and were removed (machine {ids}). "
                                                 "Known models: model1 to model4."))
        df = df[~bad_model]
        df = _drop_bad(df, df["age"].isna() | (df["age"] < 0), name, issues, "a missing or negative age")
        df = _drop_bad(df, df.duplicated("machineID"), name, issues, "a repeated machine ID")
    elif kind == "features":
        for c in C.FEATURE_COLUMNS:
            if c.startswith("model_"):
                v = df[c].astype(str).str.strip().str.lower().map(
                    {"true": True, "1": True, "1.0": True, "false": False, "0": False, "0.0": False})
                df[c] = v
            else:
                df[c] = pd.to_numeric(df[c], errors="coerce")
        df = _drop_bad(df, df[C.FEATURE_COLUMNS].isna().any(axis=1), name, issues, "missing or invalid feature values")

    if df.empty:
        issues.append(Issue("error", name, f"No usable rows left out of {n0:,} after the checks above."))
        return None
    df["machineID"] = df["machineID"].astype(int)
    return df.reset_index(drop=True)


def validate_set(files: list[ParsedFile], meta: dict | None = None) -> UploadSet:
    """Check that the uploaded files together are enough to score machines."""
    issues = [i for f in files for i in f.issues]
    by_kind: dict[str, list[ParsedFile]] = {}
    for f in files:
        if f.kind:
            by_kind.setdefault(f.kind, []).append(f)
    for kind, fs in by_kind.items():
        if len(fs) > 1:
            issues.append(Issue("error", ", ".join(f.name for f in fs),
                                f"More than one {KIND_LABELS[kind].lower()} uploaded. Combine them into one file."))
    tables = {k: fs[0].df for k, fs in by_kind.items() if fs[0].ok}

    if "failures" in by_kind:
        issues.append(Issue("info", by_kind["failures"][0].name,
                            "Failure log recognised. It is not needed to make predictions and was not used."))

    if "features" in tables:
        others = [k for k in tables if k not in ("features", "failures")]
        if others:
            issues.append(Issue("info", "", "A ready-made feature table was uploaded, so the other files were not used."))
        return UploadSet({"features": tables["features"]}, issues, "full", "features")

    if "features" in by_kind:      # recognised but failed its checks
        return UploadSet({}, issues, "full", "features")

    needed = {"telemetry": "sensor readings (datetime, machineID, volt, rotate, pressure, vibration)",
              "machines": "machine register (machineID, model, age)",
              "maintenance": "maintenance log (datetime, machineID, comp), needed for component ages"}
    for k, desc in needed.items():
        if k not in tables and k not in by_kind:
            issues.append(Issue("error", "", f"Missing file: {desc}."))
    if any(i.level == "error" for i in issues):
        return UploadSet(tables, issues)

    variant = "full"
    if "errors" not in tables:
        variant = "sensors_only"
        issues.append(Issue("warning", "", "No error log uploaded. Using the model trained without error "
                                           "features (hold-out PR-AUC 0.90 instead of 0.96)."))

    tel, mach, maint = tables["telemetry"], tables["machines"], tables["maintenance"]
    unknown = sorted(set(tel["machineID"]) - set(mach["machineID"]))
    if unknown:
        issues.append(Issue("warning", "", f"{len(unknown)} machine(s) have sensor readings but no entry in the "
                                           f"machine register and cannot be scored: {', '.join(map(str, unknown[:10]))}"))
        tel = tel[~tel["machineID"].isin(unknown)]
        tables["telemetry"] = tel
        if tel.empty:
            issues.append(Issue("error", "", "None of the machines in the sensor readings are in the machine register."))
            return UploadSet(tables, issues, variant)

    first_seen = tel.groupby("machineID")["datetime"].min()
    span_h = (tel.groupby("machineID")["datetime"].max() - first_seen).dt.total_seconds() / 3600
    short = span_h[span_h < 72].index.tolist()
    if short:
        issues.append(Issue("warning", "", f"{len(short)} machine(s) have under 72 hours of readings. Their trend "
                                           "features use a shorter window, so scores are less reliable: "
                                           + ", ".join(map(str, short[:10]))))

    no_hist = []
    for mid, t0 in first_seen.items():
        m = maint[maint["machineID"] == mid]
        comps = set(m.loc[m["datetime"] <= t0, "comp"])
        if comps != set(C.COMPONENTS):
            no_hist.append(mid)
    if no_hist:
        issues.append(Issue("warning", "", f"{len(no_hist)} machine(s) have no earlier replacement record for every "
                                           "component, so component age is unknown at first. Those time periods are "
                                           "skipped until each component has a record: "
                                           + ", ".join(map(str, no_hist[:10]))))

    if meta and "training_sensor_range" in meta:
        for s, (lo, hi) in meta["training_sensor_range"].items():
            share = float(((tel[s] < lo) | (tel[s] > hi)).mean())
            if share > 0.01:
                issues.append(Issue("warning", "", f"{share:.0%} of {s} readings are outside the range seen in "
                                                   f"training ({lo:,.1f} to {hi:,.1f}). Treat scores with care."))
    return UploadSet(tables, issues, variant)

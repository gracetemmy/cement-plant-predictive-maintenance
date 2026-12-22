import io

import numpy as np
import pandas as pd

from pdm import explain, reporting
from pdm.prediction import predict_upload
from pdm.risk import alert_episodes, categorize
from pdm.validation import read_csv, validate_set


def run(files, bundle):
    up = validate_set([read_csv(n, b) for n, b in files.items()], bundle.meta)
    assert up.ok, [i.message for i in up.issues if i.level == "error"]
    return predict_upload(up, bundle)


def test_sample_upload_matches_reference_scores(sample_bytes, bundle, reference):
    """End to end: raw CSV -> validation -> features -> model equals the stored hold-out scores
    for periods with a full 72 h of history."""
    res = run(sample_bytes, bundle)
    ids = res.latest["machineID"].tolist()
    assert len(ids) == 10
    warm = res.rows[res.rows["datetime"] >= res.rows["datetime"].min() + pd.Timedelta(hours=75)]
    m = warm.merge(reference[["machineID", "datetime", "risk"]], on=["machineID", "datetime"], suffixes=("", "_ref"))
    assert len(m) == len(warm) > 0
    assert np.allclose(m["risk"], m["risk_ref"], atol=1e-12)
    assert set(res.latest["level"]) <= {"Red", "Amber", "Green"}
    assert ((res.latest["risk"] >= 0) & (res.latest["risk"] <= 1)).all()


def test_sensors_only_path_runs(sample_bytes, bundle):
    res = run({k: v for k, v in sample_bytes.items() if k != "errors.csv"}, bundle)
    assert res.variant == "sensors_only"
    assert (res.rows["model_used"] == "Without error log").all()


def test_feature_table_upload_scores_identically(bundle, reference):
    rows = reference.sample(300, random_state=1)
    data = rows.drop(columns=["risk", "label"]).to_csv(index=False).encode()
    res = run({"features.csv": data}, bundle)
    m = res.rows.merge(rows[["machineID", "datetime", "risk"]], on=["machineID", "datetime"], suffixes=("", "_ref"))
    assert np.allclose(m["risk"], m["risk_ref"], atol=1e-9)


def test_csv_report_contains_correct_results(sample_bytes, bundle):
    res = run(sample_bytes, bundle)
    out = pd.read_csv(io.BytesIO(reporting.to_csv_bytes(reporting.risk_table(res.latest))))
    assert len(out) == len(res.latest)
    merged = out.merge(res.latest, left_on="machine_id", right_on="machineID")
    assert np.allclose(merged["failure_risk_48h_pct"], (merged["risk"] * 100).round(2))
    assert (merged["risk_level"] == merged["level"]).all()


def test_html_report_lists_attention_machines(sample_bytes, bundle):
    res = run(sample_bytes, bundle)
    html = reporting.fleet_html_report(res.latest, "now", bundle.meta, "test").decode()
    for mid in reporting.attention_list(res.latest)["machineID"]:
        assert f"<td class=n>{mid}</td>" in html
    s = reporting.summary_counts(res.latest)
    assert s["machines"].sum() == len(res.latest)


def test_categorize_boundaries():
    th = {"amber": 0.1, "red": 0.5}
    assert categorize([0.0999, 0.1, 0.4999, 0.5, 1.0], th).tolist() == ["Green", "Amber", "Amber", "Red", "Red"]


def test_alert_stays_open_until_maintenance():
    t = pd.date_range("2015-10-01", periods=6, freq="3h")
    scores = pd.DataFrame({"machineID": 1, "datetime": t, "risk": [0.01, 0.6, 0.02, 0.01, 0.3, 0.01]})
    maint = pd.DataFrame({"machineID": [1], "datetime": [t[3]], "comp": ["comp1"]})
    fails = pd.DataFrame(columns=["machineID", "datetime", "failure"])
    th = {"amber": 0.1, "red": 0.5}
    # before maintenance: still open even though risk fell back to 0.02
    a = alert_episodes(scores, maint, fails, th, t[2])
    assert a["status"].tolist() == ["Open"] and a["peak_level"].iloc[0] == "Red"
    # after maintenance at t[3] it closes; a new one opens at t[4]
    a = alert_episodes(scores, maint, fails, th, t[5])
    assert sorted(a["status"]) == ["Closed", "Open"]
    assert a.loc[a["status"] == "Closed", "closed_by"].iloc[0] == "Planned replacement"


def test_explanation_is_consistent_with_model(bundle, reference):
    row = reference.sort_values("risk").iloc[-1]
    c = explain.group_contributions(bundle, row)
    assert np.allclose(c["current_risk"], row["risk"])
    assert np.allclose(c["contribution"], c["current_risk"] - c["risk_if_typical"])
    text = explain.plain_summary(c, explain.evidence_table(bundle, row), "Red", float(row["risk"]))
    assert "not a confirmed cause" in text

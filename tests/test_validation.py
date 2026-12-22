import pandas as pd

from pdm.validation import read_csv, validate_set


def parse_all(d):
    return [read_csv(n, b) for n, b in d.items()]


def levels(issues, level):
    return [i.message for i in issues if i.level == level]


def test_sample_files_are_recognised(sample_bytes):
    files = parse_all(sample_bytes)
    assert {f.kind for f in files} == {"telemetry", "machines", "maintenance", "errors"}
    up = validate_set(files)
    assert up.ok and up.variant == "full" and up.mode == "raw"


def test_empty_file():
    assert "empty" in read_csv("x.csv", b"").issues[0].message


def test_excel_file_is_explained():
    pf = read_csv("x.csv", b"PK\x03\x04rest-of-zip")
    assert "Excel" in pf.issues[0].message and not pf.ok


def test_header_only():
    pf = read_csv("x.csv", b"datetime,machineID,errorID\n")
    assert "no data rows" in pf.issues[0].message


def test_unrecognised_file_names_missing_columns():
    pf = read_csv("x.csv", b"datetime,machineID,volt,rotate\n2015-01-01,1,1,2\n")
    assert pf.kind is None
    msg = pf.issues[0].message
    assert "sensor readings" in msg and "pressure" in msg and "vibration" in msg


def test_headers_are_case_insensitive():
    pf = read_csv("t.csv", b"DateTime,MachineID,Volt,Rotate,Pressure,Vibration\n2015-01-01 06:00,1,170,450,100,40\n")
    assert pf.kind == "telemetry" and pf.ok


def test_bad_rows_are_dropped_with_warning():
    csv = (b"datetime,machineID,volt,rotate,pressure,vibration\n"
           b"2015-01-01 06:00,1,170,450,100,40\n"
           b"not-a-date,1,170,450,100,40\n"
           b"2015-01-01 07:00,1,abc,450,100,40\n"
           b"2015-01-01 06:00,1,171,451,101,41\n")
    pf = read_csv("t.csv", csv)
    assert len(pf.df) == 1
    w = " ".join(levels(pf.issues, "warning"))
    assert "date/time" in w and "sensor values" in w and "repeated" in w


def test_unknown_machine_model_is_removed():
    pf = read_csv("m.csv", b"machineID,model,age\n1,model3,10\n2,model9,4\n")
    assert pf.df["machineID"].tolist() == [1]
    assert any("machine 2" in m for m in levels(pf.issues, "warning"))


def test_missing_required_file_is_an_error(sample_bytes):
    files = parse_all({k: v for k, v in sample_bytes.items() if k != "machines.csv"})
    up = validate_set(files)
    assert not up.ok
    assert any("machine register" in m for m in levels(up.issues, "error"))


def test_no_error_log_switches_model(sample_bytes):
    files = parse_all({k: v for k, v in sample_bytes.items() if k != "errors.csv"})
    up = validate_set(files)
    assert up.ok and up.variant == "sensors_only"
    assert any("No error log" in m for m in levels(up.issues, "warning"))


def test_duplicate_file_types_rejected(sample_bytes):
    files = parse_all(sample_bytes) + [read_csv("again.csv", sample_bytes["errors.csv"])]
    up = validate_set(files)
    assert any("More than one" in m for m in levels(up.issues, "error"))


def test_machine_missing_from_register_is_warned(sample_bytes):
    mach = pd.read_csv(__import__("io").BytesIO(sample_bytes["machines.csv"]))
    d = dict(sample_bytes)
    d["machines.csv"] = mach[mach["machineID"] != 1].to_csv(index=False).encode()
    up = validate_set(parse_all(d))
    assert up.ok
    assert any("no entry in the machine register" in m for m in levels(up.issues, "warning"))
    assert 1 not in set(up.tables["telemetry"]["machineID"])


def test_feature_table_upload(reference):
    data = reference.head(50).drop(columns=["risk", "label"]).to_csv(index=False).encode()
    up = validate_set([read_csv("features.csv", data)])
    assert up.ok and up.mode == "features"


def test_feature_table_missing_columns(reference):
    data = reference.head(5).drop(columns=["risk", "label", "age_comp1"]).to_csv(index=False).encode()
    pf = read_csv("features.csv", data)
    assert not pf.ok and "age_comp1" in pf.issues[0].message

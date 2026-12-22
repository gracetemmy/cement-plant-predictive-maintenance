import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pdm import config as C  # noqa: E402
from pdm.model import load_bundle  # noqa: E402


@pytest.fixture(scope="session")
def bundle():
    return load_bundle()


@pytest.fixture(scope="session")
def reference():
    return pd.read_parquet(C.REFERENCE_SCORES_PATH)


@pytest.fixture(scope="session")
def sample_bytes():
    return {f: (C.SAMPLE_DIR / f).read_bytes()
            for f in ("telemetry.csv", "machines.csv", "maintenance.csv", "errors.csv")}

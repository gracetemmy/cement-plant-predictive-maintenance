"""Launch the real Streamlit app headlessly and open every page."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGES = ["overview", "early_warning", "machines", "predict", "explain", "reports", "about"]


def app():
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "streamlit_app.py"), default_timeout=120)
    at.run()
    return at


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_without_errors(page):
    at = app()
    if page != "overview":
        at.switch_page(f"app/views/{page}.py").run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


def test_overview_shows_real_counts():
    at = app()
    md = " ".join(m.value for m in at.markdown)
    assert "Machines monitored" in md and ">100<" in md


def test_predict_with_sample_data():
    at = app()
    at.switch_page("app/views/predict.py").run()
    at.segmented_control[0].set_value("Use sample data").run()
    assert not at.error
    run_btn = next(b for b in at.button if b.label == "Run predictions")
    run_btn.click().run()
    assert not at.exception, [e.value for e in at.exception]
    md = " ".join(m.value for m in at.markdown)
    assert "Prediction results" in md and "10 machines scored" in md

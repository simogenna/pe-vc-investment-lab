from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
pytest.importorskip("plotly")

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def test_dashboard_runs_without_errors():
    at = st_testing.AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    labels = [m.label for m in at.metric]
    assert "IRR" in labels and "MOIC" in labels


def test_dashboard_reacts_to_case_switch():
    at = st_testing.AppTest.from_file(APP, default_timeout=120).run()
    irr_march = next(m.value for m in at.metric if m.label == "IRR")
    at.sidebar.selectbox[0].select("September").run()
    irr_sept = next(m.value for m in at.metric if m.label == "IRR")
    assert irr_march != irr_sept

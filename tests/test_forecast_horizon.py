"""Run the forecast-horizon merge (WattTime Analysis Folder/10_forecast_horizon.py) on a tiny
synthetic forecast file, so a pandas change that breaks it fails here and not on a real run.

pandas 3 removed the upper-case "H" hour alias; the script floored times with it and stopped
with "Invalid frequency: H" before producing any output.
"""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("pyarrow")
pytest.importorskip("matplotlib")
pytest.importorskip("seaborn")

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "WattTime Analysis Folder"


@pytest.fixture(scope="module")
def horizon():
    os.environ.setdefault("MPLBACKEND", "Agg")
    sys.path.insert(0, str(FOLDER))
    try:
        spec = importlib.util.spec_from_file_location("forecast_horizon", FOLDER / "10_forecast_horizon.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        yield mod
    finally:
        sys.path.remove(str(FOLDER))


def test_prepare_forecast_actuals_on_synthetic_data(horizon, tmp_path):
    hours = pd.date_range("2024-07-01 00:00", periods=6, freq="h", tz="UTC")
    actuals = pd.DataFrame({
        "region": "TEST",
        # five-minute stamps inside each hour, so flooring to the hour matters
        "point_time": hours + pd.Timedelta(minutes=5),
        "value_mean": [100.0, 200.0, 300.0, 400.0, 500.0, 600.0],
        "season": "summer",
        "hour": hours.hour,
        "day_of_week": hours.day_of_week,
        "is_weekend": False,
    })
    # Two forecasts made at 00:00 for hours 01:00 and 03:00, plus an older duplicate for 01:00
    # issued in the same generation hour, which the dedup step must drop.
    forecasts = pd.DataFrame({
        "region": "TEST",
        "point_time": [hours[1], hours[3], hours[1]],
        "generated_at": [hours[0] + pd.Timedelta(minutes=10), hours[0] + pd.Timedelta(minutes=10),
                         hours[0]],
        "value": [210.0, 330.0, 999.0],
    })
    path = tmp_path / "forecasts.parquet"
    forecasts.to_parquet(path, engine="pyarrow", index=False)

    merged = horizon.prepare_forecast_actuals(actuals, path).sort_values("point_hour")

    assert len(merged) == 2
    assert list(merged["value"]) == [210.0, 330.0]
    assert list(merged["actual_value"]) == [200.0, 400.0]
    assert list(merged["error"]) == pytest.approx([10.0, -70.0])
    assert list(merged["horizon_hours"]) == pytest.approx([50 / 60, 2 + 50 / 60])

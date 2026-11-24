"""C7: read-only checks for published C6 JSON/CSV and C5 metadata."""
import json
from pathlib import Path

import pandas as pd
import pytest

from smartstock.model.forecast_service import OUTPUT_COLUMNS
from smartstock.scripts.verify_role_c import main, verify_handoff


@pytest.fixture
def handoff(tmp_path):
    output = tmp_path / "processed"
    models = tmp_path / "models"
    output.mkdir()
    models.mkdir()
    rows = []
    for item in (1, 2):
        for h in range(1, 8):
            rows.append({
                "store": 1, "item_id": item, "origin_date": "2017-09-30",
                "forecast_date": (pd.Timestamp("2017-09-30") + pd.Timedelta(days=h)).strftime("%Y-%m-%d"),
                "horizon": h, "predicted_sales": 10.0 + item + h / 10.0,
                "model_name": "LightGBM",
            })
    pd.DataFrame(rows, columns=OUTPUT_COLUMNS).to_csv(output / "role_c_forecast_7d.csv", index=False)
    payload = {
        "schema_version": "1.0", "model_name": "LightGBM", "model_version": "lightgbm_v1",
        "trained_through": "2017-09-30", "origin_date": "2017-09-30",
        "horizon_days": 7, "n_items": 2, "n_predictions": 14,
        "prediction_columns": OUTPUT_COLUMNS, "predictions": rows,
    }
    (output / "role_c_forecast_7d.json").write_text(json.dumps(payload), encoding="utf-8")
    meta = {
        "version": "lightgbm_v1", "model_name": "LightGBM", "trained_through": "2017-09-30",
        "horizon_days": 7, "items": [1, 2], "stores": [1],
        "features": ["item"], "test_evaluated": False,
    }
    (models / "lightgbm_v1.json").write_text(json.dumps(meta), encoding="utf-8")
    # Audit only checks file exists; never unpickles this dummy model file.
    (models / "lightgbm_v1.joblib").write_bytes(b"trusted-artifact-placeholder")
    return output, models


def test_passes_csv_json_and_meta_contract(handoff):
    output, models = handoff
    result = verify_handoff(out_dir=output, model_dir=models)
    assert result["n_predictions"] == 14 and result["n_items"] == 2


def test_cli_works(handoff):
    output, models = handoff
    assert main(["--out-dir", str(output), "--model-dir", str(models)]) == 0


def test_rejects_missing_model_artifact(handoff):
    output, models = handoff
    (models / "lightgbm_v1.joblib").unlink()
    with pytest.raises(FileNotFoundError, match="Thieu file"):
        verify_handoff(out_dir=output, model_dir=models)


def test_rejects_json_csv_mismatch(handoff):
    output, models = handoff
    path = output / "role_c_forecast_7d.json"
    obj = json.loads(path.read_text(encoding="utf-8"))
    obj["predictions"][0]["predicted_sales"] += 1
    path.write_text(json.dumps(obj), encoding="utf-8")
    with pytest.raises(ValueError, match="khac gia tri"):
        verify_handoff(out_dir=output, model_dir=models)


def test_rejects_missing_horizon(handoff):
    output, models = handoff
    path = output / "role_c_forecast_7d.csv"
    df = pd.read_csv(path).iloc[:-1].copy()
    df.to_csv(path, index=False)
    with pytest.raises(ValueError, match="horizon 1..7"):
        verify_handoff(out_dir=output, model_dir=models)


def test_rejects_negative_prediction(handoff):
    output, models = handoff
    path = output / "role_c_forecast_7d.csv"
    df = pd.read_csv(path)
    df.loc[0, "predicted_sales"] = -1.0
    df.to_csv(path, index=False)
    with pytest.raises(ValueError, match="khong am"):
        verify_handoff(out_dir=output, model_dir=models)


def test_rejects_wrong_model_cutoff(handoff):
    output, models = handoff
    path = models / "lightgbm_v1.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["trained_through"] = "2017-10-01"
    path.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="trained_through"):
        verify_handoff(out_dir=output, model_dir=models)


def test_rejects_test_marked_as_evaluated(handoff):
    output, models = handoff
    path = models / "lightgbm_v1.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["test_evaluated"] = True
    path.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="test_evaluated"):
        verify_handoff(out_dir=output, model_dir=models)

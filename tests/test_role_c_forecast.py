"""C6: same C5 model, stable D/E contract, no Test leakage."""
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.lightgbm_model import fit_lightgbm
from smartstock.model.features import MODEL_FEATURES, make_model_frame
from smartstock.model.forecast_service import OUTPUT_COLUMNS, predict_7days
from smartstock.model.model_registry import save_model_bundle
from smartstock.scripts.forecast import main, run_forecast


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    dates = pd.date_range("2017-08-01", periods=58, freq="D")
    frames = []
    for item in range(1, 21):
        frames.append(pd.DataFrame({
            "store": 1, "item": item, "date": dates,
            "sales": (10 + item + np.arange(len(dates)) * 0.01
                     + np.array([1, 0, 2, 0, 3, 5, 4])[dates.day_of_week]).astype(float),
        }))
    history = pd.concat(frames, ignore_index=True)
    model, _ = fit_lightgbm(history, n_estimators=12)
    folder = tmp_path_factory.mktemp("models")
    metadata = {
        "version": "lightgbm_v1", "model_name": "LightGBM",
        "trained_through": str(dates[-1].date()), "horizon_days": 7,
        "features": MODEL_FEATURES, "stores": [1], "items": list(range(1, 21)),
        "test_evaluated": False,
    }
    save_model_bundle(model, metadata, folder)
    return history, model, metadata, folder


def test_default_has_140_rows_and_contract(bundle):
    history, _, metadata, folder = bundle
    preds = predict_7days(history, model_dir=folder)
    assert preds.columns.tolist() == OUTPUT_COLUMNS
    assert len(preds) == 140
    assert preds["item_id"].nunique() == 20
    assert set(preds["horizon"]) == set(range(1, 8))
    assert set(preds["model_name"]) == {"LightGBM"}
    assert preds["origin_date"].eq(pd.Timestamp(metadata["trained_through"])).all()
    assert (preds["forecast_date"] - preds["origin_date"]).dt.days.eq(preds["horizon"]).all()
    assert (preds["predicted_sales"] >= 0).all()
    assert np.isfinite(preds["predicted_sales"]).all()
    assert not preds.duplicated(["store", "item_id", "origin_date", "forecast_date", "horizon"]).any()


def test_predictions_equal_direct_model_call(bundle):
    history, model, metadata, folder = bundle
    origin = pd.Timestamp(metadata["trained_through"])
    pred = predict_7days(history, model_dir=folder, item_ids=[1])
    grid = pd.DataFrame([{
        "store": 1, "item": 1, "origin_date": origin,
        "forecast_date": origin + pd.Timedelta(days=h), "horizon": h,
    } for h in range(1, 8)])
    x = make_model_frame(history.loc[history["item"] == 1], grid)
    expected = np.maximum(model.predict(x[MODEL_FEATURES]), 0)
    np.testing.assert_allclose(pred["predicted_sales"], expected)


def test_selection_is_seven_rows_per_item(bundle):
    history, _, _, folder = bundle
    pred = predict_7days(history, model_dir=folder, store_id=1, item_ids=[1, 4, 20])
    assert len(pred) == 21
    assert set(pred["item_id"]) == {1, 4, 20}


def test_wrong_origin_rejected(bundle):
    history, _, metadata, folder = bundle
    origin = pd.Timestamp(metadata["trained_through"]) + pd.Timedelta(days=1)
    with pytest.raises(ValueError, match="Origin khac trained_through"):
        predict_7days(history, model_dir=folder, origin_date=origin)


def test_future_history_rejected(bundle):
    history, _, metadata, folder = bundle
    extra = history.loc[history["date"] == history["date"].max()].copy()
    extra["date"] += pd.Timedelta(days=1)
    with pytest.raises(ValueError, match="sau origin"):
        predict_7days(pd.concat([history, extra]), model_dir=folder)


def test_missing_last_day_rejected(bundle):
    history, _, _, folder = bundle
    last = history["date"].max()
    bad = history.loc[~((history["item"] == 4) & (history["date"] == last))]
    with pytest.raises(ValueError, match="Moi item"):
        predict_7days(bad, model_dir=folder)


def test_wrong_store_or_item_rejected(bundle):
    history, _, _, folder = bundle
    with pytest.raises(ValueError, match="store_id"):
        predict_7days(history, model_dir=folder, store_id=3)
    with pytest.raises(ValueError, match="item_ids"):
        predict_7days(history, model_dir=folder, item_ids=[2, 21])
    with pytest.raises(ValueError, match="item_ids"):
        predict_7days(history, model_dir=folder, item_ids=[2, 2])


def test_no_leaky_target_and_future_sales_not_used(bundle):
    history, _, _, folder = bundle
    before = predict_7days(history, model_dir=folder)
    modified = history.copy()
    modified["target_sales"] = -999999.0
    modified["actual_sales"] = 123123.0
    after = predict_7days(modified, model_dir=folder)
    np.testing.assert_allclose(before["predicted_sales"], after["predicted_sales"])
    assert "target_sales" not in before.columns
    assert "actual_sales" not in before.columns


def test_cli_export_and_no_test_requested(bundle, tmp_path, monkeypatch):
    history, _, metadata, folder = bundle
    days = history["date"].unique()
    split = pd.Timestamp(days[len(days)//2])
    stub = SimpleNamespace(
        train=history.loc[history["date"] < split],
        val=history.loc[history["date"] >= split],
        test=None,
    )
    requests = []
    def loader(**kwargs):
        requests.append(kwargs)
        assert kwargs["include_test"] is False
        return stub
    monkeypatch.setattr(data_access, "load_splits", loader)
    assert main(["--source", "kaggle", "--model-dir", str(folder), "--out-dir", str(tmp_path)]) == 0
    assert requests == [{"include_test": False, "kaggle_train": None, "source": "kaggle"}]
    csv_path, json_path = tmp_path / "role_c_forecast_7d.csv", tmp_path / "role_c_forecast_7d.json"
    assert csv_path.is_file() and json_path.is_file()
    csv = pd.read_csv(csv_path)
    obj = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(csv) == len(obj["predictions"]) == 140
    assert obj["trained_through"] == metadata["trained_through"]
    assert obj["origin_date"] == metadata["trained_through"]
    assert obj["model_version"] == "lightgbm_v1"
    assert not set(csv.columns).intersection({"actual_sales", "target_sales"})


def test_fitted_model_missing_rejected(bundle, tmp_path):
    history, _, _, _ = bundle
    with pytest.raises(FileNotFoundError):
        predict_7days(history, model_dir=tmp_path)

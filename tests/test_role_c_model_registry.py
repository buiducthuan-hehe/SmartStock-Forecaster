"""C5: same Validation reference, selected model, fit/save/load, no Test."""
from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.evaluation import (
    build_contract, build_reference, make_rolling_origin_frame,
)
from smartstock.model.features import MODEL_FEATURES, make_model_frame
from smartstock.model.model_registry import (
    get_validation_selection, load_model_bundle, save_model_bundle,
)
from smartstock.scripts.save_model import fit_and_save_selected_model, main


def _splits():
    dates = pd.date_range("2016-08-01", periods=105, freq="D")
    frames = []
    for item in (1, 2):
        frames.append(pd.DataFrame({
            "date": dates, "store": 1, "item": item,
            "sales": np.maximum(0, np.rint(13 + item + np.arange(105)*0.04
                + np.array([0, 1, 2, 3, 2, 4, 5])[dates.day_of_week])).astype(int),
        }))
    history = pd.concat(frames, ignore_index=True)
    train = history.loc[history["date"] < dates[80]].copy()
    val = history.loc[history["date"] >= dates[80]].copy()
    frame = make_rolling_origin_frame(history, first_origin=dates[79], last_date=dates[-1])
    return SimpleNamespace(train=train, val=val, val_features=frame, test=None)


def _benchmark(folder, features, wape=(10.8, 11.6, 15.1, 20.7)):
    ref = build_reference(features)
    contract = build_contract(ref, "validation", ["LightGBM", "ETS", "Seasonal_Naive", "Last_Value"])
    (folder / "benchmark_contract.json").write_text(json.dumps(contract), encoding="utf-8")
    pd.DataFrame({
        "model_name": ["LightGBM", "ETS", "Seasonal_Naive", "Last_Value"],
        "n_samples": [len(ref)]*4,
        "MAE": [6.08, 6.55, 8.52, 11.65],
        "WAPE": list(wape),
    }).to_csv(folder / "benchmark_metrics_overall.csv", index=False)


def test_valid_champion_from_benchmark(tmp_path):
    splits = _splits()
    _benchmark(tmp_path, splits.val_features)
    selected = get_validation_selection(tmp_path, splits.val_features)
    assert selected["model_name"] == "LightGBM"
    assert selected["validation_wape"] == pytest.approx(10.8)
    assert selected["validation_n_samples"] == len(splits.val_features)


def test_wrong_validation_reference_rejected(tmp_path):
    splits = _splits()
    _benchmark(tmp_path, splits.val_features)
    changed = splits.val_features.iloc[:-1].copy()
    with pytest.raises(ValueError, match="fingerprint"):
        get_validation_selection(tmp_path, changed)


def test_requires_four_comparable_models(tmp_path):
    splits = _splits()
    _benchmark(tmp_path, splits.val_features)
    p = tmp_path / "benchmark_metrics_overall.csv"
    pd.read_csv(p).head(3).to_csv(p, index=False)
    with pytest.raises(ValueError, match="4 mo hinh"):
        get_validation_selection(tmp_path, splits.val_features)


def test_cannot_select_lightgbm_if_ets_is_better(tmp_path):
    splits = _splits()
    _benchmark(tmp_path, splits.val_features, wape=(12.0, 10.0, 15.0, 20.0))
    with pytest.raises(ValueError, match="khong dung dau"):
        get_validation_selection(tmp_path, splits.val_features)


def test_missing_benchmark_rejected(tmp_path):
    with pytest.raises(FileNotFoundError, match="Thieu benchmark"):
        get_validation_selection(tmp_path, _splits().val_features)


def test_save_and_reload_and_forecast(tmp_path):
    splits = _splits()
    _benchmark(tmp_path, splits.val_features)
    output = tmp_path / "models"
    metadata = fit_and_save_selected_model(
        splits.train, splits.val, splits.val_features, tmp_path, output,
    )
    assert metadata["trained_through"] == str(splits.val["date"].max().date())
    assert metadata["test_evaluated"] is False
    assert (output / "lightgbm_v1.joblib").is_file()
    assert (output / "lightgbm_v1.json").is_file()
    model, loaded = load_model_bundle(output)
    assert loaded == metadata
    history = pd.concat([splits.train, splits.val], ignore_index=True)
    last = history["date"].max()
    grid = pd.DataFrame([{"store": 1, "item": item, "origin_date": last,
                          "forecast_date": last + pd.Timedelta(days=h), "horizon": h}
                         for item in (1, 2) for h in range(1, 8)])
    features = make_model_frame(history, grid)
    forecast = model.predict(features[MODEL_FEATURES])
    assert len(forecast) == 14 and np.isfinite(forecast).all()


def test_no_test_requested_on_cli(monkeypatch, tmp_path):
    splits = _splits()
    _benchmark(tmp_path, splits.val_features)
    calls = []

    def fake_loader(**kwargs):
        calls.append(kwargs)
        assert kwargs["include_test"] is False
        return splits

    monkeypatch.setattr(data_access, "load_splits", fake_loader)
    monkeypatch.setattr(data_access, "PROCESSED_DIR", tmp_path)
    assert main(["--source", "role_a", "--model-dir", str(tmp_path / "models")]) == 0
    assert calls == [{"include_test": False, "kaggle_train": None, "source": "role_a"}]


def test_reject_refit_hyperparameter_change(tmp_path):
    splits = _splits()
    _benchmark(tmp_path, splits.val_features)
    with pytest.raises(ValueError, match="n_estimators=180"):
        fit_and_save_selected_model(splits.train, splits.val, splits.val_features,
                                    tmp_path, tmp_path / "models", n_estimators=50)


def test_incompatible_features_rejected(tmp_path):
    splits = _splits()
    _benchmark(tmp_path, splits.val_features)
    folder = tmp_path / "models"
    fit_and_save_selected_model(splits.train, splits.val, splits.val_features, tmp_path, folder)
    meta_path = folder / "lightgbm_v1.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["features"] = list(MODEL_FEATURES)[::-1]
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match="metadata"):
        load_model_bundle(folder)


def test_reject_invalid_version(tmp_path):
    with pytest.raises(ValueError, match="version"):
        load_model_bundle(tmp_path, version="../../bad")

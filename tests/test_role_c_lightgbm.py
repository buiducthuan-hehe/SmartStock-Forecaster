"""Test C2: data leakage, schema chung B/C, train/val separation."""
import numpy as np
import pandas as pd
import pytest

from smartstock.model.algorithms.evaluation import (
    align_to_reference, build_reference, make_rolling_origin_frame,
)
from smartstock.model.algorithms.lightgbm_model import (
    MODEL_FEATURES, make_model_frame, train_and_predict,
)


def _tiny_splits():
    dates = pd.date_range("2016-09-01", periods=118, freq="D")
    base = []
    for item in (1, 2):
        frame = pd.DataFrame({
            "store": 1, "item": item, "date": dates,
            "sales": np.maximum(0, np.rint(15 + item + np.arange(len(dates))*0.02 +
                np.array([0,1,2,3,2,4,5])[dates.dayofweek])).astype(int),
        })
        base.append(frame)
    data = pd.concat(base, ignore_index=True)
    train = data[data["date"] < "2016-12-01"].copy()
    val = data[data["date"] >= "2016-12-01"].copy()
    grid = make_rolling_origin_frame(data, first_origin="2016-11-30", last_date=dates[-1])
    return train, val, grid


def test_model_features_do_not_use_target_or_actual():
    assert "target_sales" not in MODEL_FEATURES
    assert "actual_sales" not in MODEL_FEATURES
    train, val, grid = _tiny_splits()
    x = make_model_frame(pd.concat([train, val]), grid)
    assert x[MODEL_FEATURES].notna().all().all()
    altered = grid.copy()
    altered["target_sales"] = 999999
    y = make_model_frame(pd.concat([train, val]), altered)
    pd.testing.assert_frame_equal(x[MODEL_FEATURES], y[MODEL_FEATURES])


def test_future_sales_do_not_change_origin_features():
    train, val, grid = _tiny_splits()
    h = pd.concat([train, val], ignore_index=True)
    origin = pd.Timestamp("2016-11-30")
    subset = grid[grid["origin_date"] == origin]
    before = make_model_frame(h, subset)
    altered = h.copy()
    altered.loc[altered["date"] > origin, "sales"] = 1000000
    after = make_model_frame(altered, subset)
    pd.testing.assert_frame_equal(before[MODEL_FEATURES], after[MODEL_FEATURES])


def test_lightgbm_prediction_matches_role_b_reference():
    train, val, grid = _tiny_splits()
    _, preds, n = train_and_predict(train, val, grid, n_estimators=10)
    reference = build_reference(grid)
    assert n > 0 and len(preds) == len(grid)
    assert (preds["predicted_sales"] >= 0).all()
    assert np.isfinite(preds["predicted_sales"]).all()
    assert set(preds["model_name"]) == {"LightGBM"}
    aligned = align_to_reference(preds, reference)
    assert len(aligned) == len(reference)


def test_overlapping_train_val_rejected():
    train, val, grid = _tiny_splits()
    val.loc[:, "date"] = pd.Timestamp("2016-11-01")
    with pytest.raises(ValueError, match="tac[h]? rieng|thoi gian"):
        train_and_predict(train, val, grid, n_estimators=5)


def test_bad_horizon_rejected():
    train, val, grid = _tiny_splits()
    bad = grid.head(1).copy()
    bad["horizon"] = 8
    with pytest.raises(ValueError, match="Horizon"):
        make_model_frame(train, bad)


def test_missing_history_rejected():
    train, val, grid = _tiny_splits()
    early = grid.head(1).copy()
    early.loc[:, "origin_date"] = pd.Timestamp("2016-09-02")
    early.loc[:, "forecast_date"] = early["origin_date"] + pd.Timedelta(days=1)
    early.loc[:, "horizon"] = 1
    with pytest.raises(ValueError, match="28 ngay"):
        make_model_frame(train, early)

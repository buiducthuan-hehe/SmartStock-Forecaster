"""Role C3: tests for weekly additive ETS forecasting and B contract."""
import numpy as np
import pandas as pd
import pytest
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from smartstock.model.algorithms.evaluation import (
    align_to_reference, build_reference, make_rolling_origin_frame,
)
from smartstock.model.algorithms.ets_model import fit_item_ets, train_and_predict


def _frames(n_train=120, n_val=21, items=(1, 2)):
    days = pd.date_range("2016-09-01", periods=n_train + n_val)
    rows = []
    for item in items:
        y = 25 + 2 * item + 0.035 * np.arange(len(days)) + 5 * np.sin(2*np.pi*np.arange(len(days))/7)
        rows.append(pd.DataFrame({
            "store": 1, "item": item, "date": days, "sales": np.maximum(0, y),
        }))
    full = pd.concat(rows, ignore_index=True)
    train = full.loc[full["date"] <= days[n_train - 1]].copy()
    val = full.loc[full["date"] > days[n_train - 1]].copy()
    reference_grid = make_rolling_origin_frame(full, days[n_train - 1], days[-1])
    return train, val, reference_grid


def test_state_forecast_at_train_end_matches_statsmodels():
    train, _, _ = _frames(items=(1,))
    y = train["sales"].to_numpy(float)
    ref = ExponentialSmoothing(y, trend="add", seasonal="add", seasonal_periods=7,
                                initialization_method="estimated").fit(optimized=True, use_brute=False)
    our = fit_item_ets(y).forecast()
    assert np.allclose(our, np.maximum(0, ref.forecast(7)), atol=1e-5)


def test_ets_long_matches_role_b_reference():
    train, val, grid = _frames()
    pred, params = train_and_predict(train, val, grid)
    assert len(pred) == len(grid)
    assert len(params) == 2
    assert set(pred["model_name"]) == {"ETS"}
    assert np.isfinite(pred["predicted_sales"]).all()
    assert (pred["predicted_sales"] >= 0).all()
    ref = build_reference(grid)
    aligned = align_to_reference(pred, ref)
    assert len(aligned) == len(ref)


def test_future_validation_sales_not_used_before_origin():
    train, val, grid = _frames(items=(1,))
    baseline, _ = train_and_predict(train, val, grid)
    changed = val.copy()
    # Modify all sales AFTER the first origin; its forecast must remain identical.
    first_origin = grid["origin_date"].min()
    changed.loc[changed["date"] > first_origin, "sales"] += 2000
    new, _ = train_and_predict(train, changed, grid)
    first = baseline.loc[baseline["origin_date"] == first_origin, "predicted_sales"]
    again = new.loc[new["origin_date"] == first_origin, "predicted_sales"]
    assert np.allclose(first, again)


def test_validation_target_sales_never_becomes_feature():
    train, val, grid = _frames(items=(1,))
    orig, _ = train_and_predict(train, val, grid)
    tampered = grid.copy()
    tampered["target_sales"] = 999999999.0
    again, _ = train_and_predict(train, val, tampered)
    assert np.allclose(orig["predicted_sales"], again["predicted_sales"])


def test_missing_days_are_rejected():
    train, val, grid = _frames(items=(1,))
    missing = train.drop(train.index[40])
    with pytest.raises(ValueError, match="khuyet ngay"):
        train_and_predict(missing, val, grid)


def test_invalid_horizon_and_unknown_series_rejected():
    train, val, grid = _frames(items=(1,))
    broken = grid.copy()
    broken.loc[broken.index[0], "horizon"] = 8
    with pytest.raises(ValueError, match="Horizon"):
        train_and_predict(train, val, broken)
    broken2 = grid.copy()
    broken2.loc[broken2.index[0], "item"] = 999
    with pytest.raises(ValueError, match="khong co trong"):
        train_and_predict(train, val, broken2)


def test_short_history_rejected():
    with pytest.raises(ValueError, match="14 ngay"):
        fit_item_ets(np.arange(12, dtype=float))


def test_online_update_matches_statsmodels_fixed_parameters():
    train, val, _ = _frames(items=(1,))
    y = train["sales"].to_numpy(float)
    base = ExponentialSmoothing(y, trend="add", seasonal="add", seasonal_periods=7,
                                initialization_method="estimated").fit(optimized=True, use_brute=False)
    params = base.params
    state = fit_item_ets(y)
    # Update with 3 observations; prediction at that origin should match a
    # full Holt-Winters filter with FROZEN smoothing and initialization.
    next_sales = val.sort_values("date")["sales"].iloc[:3].to_numpy(float)
    for sale in next_sales:
        state.update(sale)
    ref = ExponentialSmoothing(
        np.concatenate([y, next_sales]), trend="add", seasonal="add",
        seasonal_periods=7, initialization_method="known",
        initial_level=params["initial_level"],
        initial_trend=params["initial_trend"],
        initial_seasonal=params["initial_seasons"],
    ).fit(smoothing_level=params["smoothing_level"],
          smoothing_trend=params["smoothing_trend"],
          smoothing_seasonal=params["smoothing_seasonal"], optimized=False)
    assert np.allclose(state.forecast(), np.maximum(0, ref.forecast(7)), atol=1e-5)

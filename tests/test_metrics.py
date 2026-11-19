import numpy as np
import pandas as pd
import pytest

from smartstock.model.algorithms.baselines import (
    calculate_mae,
    calculate_wape,
    evaluate_predictions,
    generate_baseline_predictions,
    predictions_to_long,
)


def test_mae_known_values():
    assert calculate_mae([10, 20, 30], [12, 18, 33]) == pytest.approx(7 / 3)


def test_wape_known_values():
    assert calculate_wape([10, 20, 30], [12, 18, 33]) == pytest.approx(11.6666666667)


def test_wape_zero_denominator_returns_nan():
    assert np.isnan(calculate_wape([0, 0], [1, 2]))


def test_metrics_reject_different_shapes():
    with pytest.raises(ValueError):
        calculate_mae([1, 2], [1])


def test_last_value_and_seasonal_naive_follow_role_a_origins():
    dates = pd.date_range("2016-12-20", periods=20, freq="D")
    sales = np.arange(20, dtype=float) + 10

    train = pd.DataFrame({
        "date": dates[:12],
        "store": 1,
        "item": 1,
        "sales": sales[:12],
    })
    val = pd.DataFrame({
        "date": dates[12:],
        "store": 1,
        "item": 1,
        "sales": sales[12:],
    })

    # One origin with 7 forecast horizons, matching Role A's A5 schema.
    origin = dates[11]
    forecast_dates = pd.date_range(origin + pd.Timedelta(days=1), periods=7)
    features = pd.DataFrame({
        "store": 1,
        "item": 1,
        "origin_date": [origin] * 7,
        "forecast_date": forecast_dates,
        "horizon": range(1, 8),
        "target_sales": [sales[12 + i] for i in range(7)],
    })

    result = generate_baseline_predictions(train, val, features)

    assert result["Last_Value"].tolist() == [sales[11]] * 7
    expected_seasonal = [
        sales[(forecast_date - pd.Timedelta(days=7) - dates[0]).days]
        for forecast_date in forecast_dates
    ]
    assert result["Seasonal_Naive"].tolist() == expected_seasonal
    assert result["horizon"].tolist() == list(range(1, 8))


def test_seasonal_naive_does_not_use_future_relative_to_origin():
    dates = pd.date_range("2016-12-20", periods=20, freq="D")
    data = pd.DataFrame({
        "date": dates,
        "store": 1,
        "item": 1,
        "sales": np.arange(20) + 1,
    })
    origin = dates[11]
    forecast_date = origin + pd.Timedelta(days=7)

    train = data.iloc[:12].copy()
    val = data.iloc[12:].copy()
    features = pd.DataFrame({
        "store": [1],
        "item": [1],
        "origin_date": [origin],
        "forecast_date": [forecast_date],
        "horizon": [7],
        "target_sales": [val.iloc[6]["sales"]],
    })

    result = generate_baseline_predictions(train, val, features)
    assert result.loc[0, "Seasonal_Naive"] == data.loc[11, "sales"]


def test_validation_label_mismatch_is_rejected():
    dates = pd.date_range("2016-12-20", periods=20, freq="D")
    data = pd.DataFrame({
        "date": dates,
        "store": 1,
        "item": 1,
        "sales": np.arange(20) + 1,
    })
    train, val = data.iloc[:12].copy(), data.iloc[12:].copy()
    origin = dates[11]
    forecast_date = dates[12]
    features = pd.DataFrame({
        "store": [1],
        "item": [1],
        "origin_date": [origin],
        "forecast_date": [forecast_date],
        "horizon": [1],
        "target_sales": [999],
    })

    with pytest.raises(ValueError, match="khong khop"):
        generate_baseline_predictions(train, val, features)


def test_evaluation_outputs_all_required_groups():
    predictions = pd.DataFrame({
        "store": [1, 1, 1, 1],
        "item": [1, 1, 2, 2],
        "origin_date": pd.to_datetime(["2017-01-01"] * 4),
        "forecast_date": pd.to_datetime([
            "2017-01-02", "2017-01-03", "2017-01-02", "2017-01-03"
        ]),
        "horizon": [1, 2, 1, 2],
        "actual_sales": [10, 20, 30, 40],
        "Last_Value": [9, 19, 29, 39],
        "Seasonal_Naive": [8, 18, 28, 38],
    })

    metrics = evaluate_predictions(predictions)

    assert set(metrics) == {
        "overall", "by_item", "by_horizon", "by_item_horizon"
    }
    assert len(metrics["overall"]) == 2
    assert set(metrics["overall"]["model_name"]) == {
        "Last_Value", "Seasonal_Naive"
    }
    assert set(metrics["by_item"]["item_id"]) == {1, 2}
    assert set(metrics["by_horizon"]["horizon"]) == {1, 2}
    assert len(predictions_to_long(predictions)) == 8

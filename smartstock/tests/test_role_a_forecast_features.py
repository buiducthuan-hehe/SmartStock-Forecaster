"""A5 – Tests bảo đảm đặc trưng dự báo 7 ngày không dùng doanh số tương lai."""

import pandas as pd
import pytest

from smartstock.data.scripts.forecast_features import (
    FEATURE_COLUMNS, MODEL_FEATURE_COLUMNS,
    make_direct_features, run_feature_pipeline,
)


def panel(start="2020-01-01", n=75, stores=(1,), items=(1,)):
    days = pd.date_range(start, periods=n, freq="D")
    rows = [
        (d, store, item, i + item)
        for store in stores for item in items for i, d in enumerate(days)
    ]
    return pd.DataFrame(rows, columns=["date", "store", "item", "sales"])


def create(df=None, start="2020-02-10", end="2020-03-10", **kwargs):
    if df is None:
        df = panel()
    return make_direct_features(df, start, end, **kwargs)


def test_feature_schema_and_allowed_model_columns():
    out = create()
    assert out.columns.tolist() == FEATURE_COLUMNS
    assert "target_sales" not in MODEL_FEATURE_COLUMNS
    assert "forecast_date" not in MODEL_FEATURE_COLUMNS
    assert "origin_date" not in MODEL_FEATURE_COLUMNS
    assert out[MODEL_FEATURE_COLUMNS].notna().all().all()


def test_all_seven_horizons_one_origin():
    out = create()
    origin = pd.Timestamp("2020-02-09")
    group = out.loc[out.origin_date.eq(origin)]
    assert group.horizon.tolist() == list(range(1, 8))
    assert group.forecast_date.min() == pd.Timestamp("2020-02-10")
    assert group.forecast_date.max() == pd.Timestamp("2020-02-16")


def test_features_only_use_history_at_origin():
    original = panel()
    altered = original.copy()
    # Sửa 1 nhãn tương lai, không làm thay đổi feature tại origin cũ.
    future = pd.Timestamp("2020-02-12")
    altered.loc[altered.date.eq(future), "sales"] = 999999
    a = create(original)
    b = create(altered)
    mask_a = a.origin_date.eq(pd.Timestamp("2020-02-09"))
    mask_b = b.origin_date.eq(pd.Timestamp("2020-02-09"))
    pd.testing.assert_frame_equal(
        a.loc[mask_a, MODEL_FEATURE_COLUMNS].reset_index(drop=True),
        b.loc[mask_b, MODEL_FEATURE_COLUMNS].reset_index(drop=True),
    )
    target_a = a.loc[mask_a & a.forecast_date.eq(future), "target_sales"].iloc[0]
    target_b = b.loc[mask_b & b.forecast_date.eq(future), "target_sales"].iloc[0]
    assert target_a != target_b


def test_exact_lags_and_rolling_at_origin():
    out = create()
    row = out.loc[out.origin_date.eq(pd.Timestamp("2020-02-09"))].iloc[0]
    original = panel().set_index("date")["sales"]
    history = original.loc[:"2020-02-09"]
    assert row.lag_1 == history.iloc[-1]
    assert row.lag_7 == history.iloc[-7]
    assert row.lag_14 == history.iloc[-14]
    assert row.lag_28 == history.iloc[-28]
    assert row.rolling_mean_7 == pytest.approx(history.iloc[-7:].mean())
    assert row.rolling_mean_28 == pytest.approx(history.iloc[-28:].mean())


def test_target_calendar_features_are_known_in_advance():
    out = create()
    row = out.loc[out.forecast_date.eq(pd.Timestamp("2020-02-15"))].iloc[0]
    assert row.target_day_of_week == 5  # Thu Bay
    assert row.target_is_weekend == 1
    assert row.target_month == 2
    assert row.target_year == 2020


def test_all_forecasts_stay_in_target_period():
    out = create()
    assert out.forecast_date.between("2020-02-10", "2020-03-10").all()
    assert out.groupby("origin_date").horizon.nunique().eq(7).all()
    assert (out.forecast_date > out.origin_date).all()


def test_grouping_items_no_cross_contamination():
    df = panel(items=(1, 2))
    df.loc[df.item.eq(2), "sales"] += 1000
    out = create(df)
    pivot = out.loc[out.origin_date.eq(pd.Timestamp("2020-02-09")) & out.horizon.eq(1)]
    assert pivot.loc[pivot.item.eq(2), "lag_1"].iloc[0] - pivot.loc[pivot.item.eq(1), "lag_1"].iloc[0] == 1001


def test_unsorted_input_same_result():
    df = panel()
    ordered = create(df)
    shuffled = create(df.sample(frac=1.0, random_state=42))
    pd.testing.assert_frame_equal(ordered, shuffled)


def test_does_not_mutate_source():
    df = panel()
    original = df.copy(deep=True)
    create(df)
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize("h", [0, -1, 1.5, True])
def test_invalid_horizon(h):
    with pytest.raises(ValueError, match="horizon"):
        create(horizon=h)


def test_insufficient_history():
    with pytest.raises(ValueError, match="28 ngày lịch sử"):
        create(panel(n=33), "2020-01-02", "2020-01-15")


def test_invalid_min_history():
    with pytest.raises(ValueError, match="min_history"):
        create(min_history=14)


def test_inverted_target_dates():
    with pytest.raises(ValueError, match="target_start"):
        create(start="2020-03-10", end="2020-02-10")


def test_interval_too_short():
    with pytest.raises(ValueError, match="ngắn hơn"):
        create(start="2020-02-10", end="2020-02-13")


def test_missing_day_rejected():
    df = panel()
    df = df.loc[~df.date.eq(pd.Timestamp("2020-02-04"))].copy()
    with pytest.raises(ValueError, match="Dữ liệu không đạt"):
        create(df)


def test_duplicate_key_rejected():
    df = panel()
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="Dữ liệu không đạt"):
        create(df)


def test_negative_sales_rejected():
    df = panel()
    df.loc[0, "sales"] = -1
    with pytest.raises(ValueError, match="Dữ liệu không đạt"):
        create(df)


def test_pipeline_uses_only_train_val_files(tmp_path):
    days = pd.date_range("2013-01-01", "2017-09-30")
    df = pd.DataFrame({"date": days, "store": 1, "item": 1, "sales": 10})
    train = df[df.date.le("2016-12-31")]
    val = df[df.date.ge("2017-01-01")]
    train_path, val_path = tmp_path / "train.csv", tmp_path / "val.csv"
    train.to_csv(train_path, index=False)
    val.to_csv(val_path, index=False)
    report = run_feature_pipeline(train_path, val_path, tmp_path / "out")
    # 267 origin * 7 horizon * 1 item = 1869 forecast samples.
    assert report["val"]["rows"] == 267 * 7
    assert report["train"]["rows"] == (1461 - 28 - 7 + 1) * 7
    features = pd.read_csv(tmp_path / "out" / "val_features_7d.csv")
    first = features.loc[features.origin_date.eq("2016-12-31")]
    assert len(first) == 7
    assert first.forecast_date.min() == "2017-01-01"
    assert first.forecast_date.max() == "2017-01-07"
    assert (tmp_path / "out" / "feature_manifest.json").exists()


def test_wrong_val_boundary_rejected(tmp_path):
    df = pd.DataFrame({"date": pd.date_range("2013-01-01", "2017-09-30"),
                       "store": 1, "item": 1, "sales": 10})
    train, val = df[df.date.le("2016-12-31")], df[df.date.ge("2017-01-02")]
    trpath, vapath = tmp_path/"train.csv", tmp_path/"val.csv"
    train.to_csv(trpath, index=False)
    val.to_csv(vapath, index=False)
    with pytest.raises(ValueError, match="Validation không khớp"):
        run_feature_pipeline(trpath, vapath, tmp_path / "out")

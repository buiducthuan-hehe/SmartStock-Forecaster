"""A3: kiểm thử lọc cửa hàng và mặt hàng. Không yêu cầu Kaggle CSV."""

import pandas as pd
import pytest

from smartstock.data.scripts.data_selection import (
    select_store_items,
    run_selection,
)


def demo_data():
    rows = [
        {"date": day, "store": store, "item": item, "sales": day.day + item + store}
        for store in (1, 2)
        for item in (1, 2, 3)
        for day in pd.date_range("2017-01-01", periods=3, freq="D")
    ]
    return pd.DataFrame(rows).sample(frac=1, random_state=42).reset_index(drop=True)


def test_filter_correct_store_and_items():
    df = demo_data()
    actual = select_store_items(df, store_id=1, item_ids=[1, 2])
    assert len(actual) == 6
    assert set(actual["store"]) == {1}
    assert set(actual["item"]) == {1, 2}
    assert actual.sort_values(["store", "item", "date"]).reset_index(drop=True).equals(actual)


def test_filter_does_not_modify_original():
    df = demo_data()
    before = df.copy(deep=True)
    select_store_items(df, store_id=1, item_ids=[2])
    pd.testing.assert_frame_equal(df, before)


def test_missing_item_is_rejected():
    with pytest.raises(ValueError, match="Thiếu mặt hàng"):
        select_store_items(demo_data(), store_id=1, item_ids=[1, 99])


def test_wrong_store_is_rejected():
    with pytest.raises(ValueError, match="Không có dữ liệu"):
        select_store_items(demo_data(), store_id=99, item_ids=[1])


@pytest.mark.parametrize("store,items", [
    (0, [1]), (-1, [1]), (True, [1]), (1, []), (1, [1, 1]),
    (1, [0]), (1, [False]),
])
def test_invalid_arguments(store, items):
    with pytest.raises(ValueError):
        select_store_items(demo_data(), store, items)


def test_missing_column_is_rejected():
    with pytest.raises(ValueError, match="Thiếu cột"):
        select_store_items(demo_data().drop(columns="sales"), 1, [1])


def test_a1_a2_a3_end_to_end_small_csv(tmp_path):
    df = demo_data().sort_values(["date", "store", "item"])
    csv_path = tmp_path / "train.csv"
    output_path = tmp_path / "processed" / "selected.csv"
    df.to_csv(csv_path, index=False, date_format="%Y-%m-%d")
    info = run_selection(csv_path, output_path, store_id=1, item_ids=[1, 2])
    assert info["rows"] == 6
    assert info["days_per_item"] == 3
    assert output_path.exists()
    assert len(pd.read_csv(output_path)) == 6


def test_a2_rejects_missing_day_before_selection(tmp_path):
    df = demo_data()
    df = df.loc[~((df["store"] == 1) & (df["item"] == 1) & (df["date"] == "2017-01-02"))]
    csv_path = tmp_path / "train.csv"
    df.to_csv(csv_path, index=False, date_format="%Y-%m-%d")
    with pytest.raises(ValueError, match="missing_days_total"):
        run_selection(csv_path, tmp_path / "selected.csv", store_id=1, item_ids=[1])

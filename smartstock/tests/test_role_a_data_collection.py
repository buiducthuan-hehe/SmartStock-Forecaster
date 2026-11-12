"""Kiểm thử đọc dữ liệu SmartStock (A1)."""

import pandas as pd
import pytest

from smartstock.data.scripts.data_collection import (
    load_sales_data, summarize_sales_data
)


def test_valid_csv(tmp_path):
    path = tmp_path / "train.csv"
    path.write_text(
        "date,store,item,sales\n"
        "2017-01-01,1,2,15\n"
        "2017-01-02,1,2,0\n",
        encoding="utf-8",
    )
    df = load_sales_data(path)
    assert len(df) == 2
    assert pd.api.types.is_datetime64_any_dtype(df["date"])
    assert summarize_sales_data(df)["zero_sales"] == 1


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_sales_data(tmp_path / "missing.csv")


def test_missing_column(tmp_path):
    path = tmp_path / "missing_col.csv"
    path.write_text("date,store,item\n2017-01-01,1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Thiếu cột"):
        load_sales_data(path)


def test_invalid_date(tmp_path):
    path = tmp_path / "bad_date.csv"
    path.write_text(
        "date,store,item,sales\n2017-99-01,1,2,15\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Ngày không hợp lệ"):
        load_sales_data(path)


def test_invalid_numeric(tmp_path):
    path = tmp_path / "bad_sales.csv"
    path.write_text(
        "date,store,item,sales\n2017-01-01,1,2,abc\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="sales"):
        load_sales_data(path)

"""Đọc và kiểm tra cấu trúc CSV bán hàng cho SmartStock-Forecaster (vai trò A1).

Chạy từ thư mục gốc:
    python -m smartstock.data.scripts.data_collection
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd

REQUIRED_COLUMNS = ("date", "store", "item", "sales")

# /project/smartstock/data/scripts/data_collection.py -> /project
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_PATH = PROJECT_ROOT / "smartstock/data/raw_data/train.csv"


def load_sales_data(path: str | Path = DEFAULT_DATA_PATH) -> pd.DataFrame:
    """Đọc CSV, kiểm tra các trường bắt buộc và chuyển về kiểu thống nhất.

    Hàm này chưa tự xóa dòng trùng hoặc dữ liệu âm; đó là trách nhiệm
    của bước Data Cleaning và phải được báo cáo công khai.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy dữ liệu: {path}")

    try:
        df = pd.read_csv(path, low_memory=False)
    except (OSError, pd.errors.ParserError, UnicodeError) as exc:
        raise ValueError(f"Không đọc được CSV: {path}") from exc

    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    if missing_columns:
        raise ValueError(f"Thiếu cột bắt buộc: {missing_columns}")
    if df.empty:
        raise ValueError("Tập dữ liệu trống")

    df = df.loc[:, list(REQUIRED_COLUMNS)].copy()

    # Chỉ chấp nhận ngày ISO yyyy-mm-dd; không phỏng đoán sai định dạng.
    date_parsed = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    if date_parsed.isna().any():
        raise ValueError(
            f"Ngày không hợp lệ hoặc bị thiếu: {int(date_parsed.isna().sum())} dòng"
        )
    df["date"] = date_parsed

    for col in ("store", "item", "sales"):
        values = pd.to_numeric(df[col], errors="coerce")
        if values.isna().any():
            raise ValueError(f"Cột {col} bị thiếu hoặc không phải số")
        if not (values % 1 == 0).all():
            raise ValueError(f"Cột {col} phải chứa số nguyên")
        df[col] = values.astype("int64")

    return df


def summarize_sales_data(df: pd.DataFrame) -> dict:
    """Tổng hợp dữ liệu để người A kiểm tra, không sửa dữ liệu."""
    return {
        "rows": int(len(df)),
        "columns": list(df.columns),
        "stores": int(df["store"].nunique()),
        "items": int(df["item"].nunique()),
        "first_date": df["date"].min().date().isoformat(),
        "last_date": df["date"].max().date().isoformat(),
        "missing_cells": int(df.isna().sum().sum()),
        "duplicate_keys": int(
            df.duplicated(subset=["date", "store", "item"]).sum()
        ),
        "negative_sales": int((df["sales"] < 0).sum()),
        "zero_sales": int((df["sales"] == 0).sum()),
    }


if __name__ == "__main__":
    import json
    data = load_sales_data()
    print(json.dumps(summarize_sales_data(data), ensure_ascii=False, indent=2))

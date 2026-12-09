"""A3: Chọn một cửa hàng và danh sách mặt hàng để dự báo.

Quy ước đề xuất từ EDA hiện có: store=1, items=1..20.
Nhóm phải phê duyệt chính thức phạm vi trước khi dùng trong thực nghiệm.

Dữ liệu CSV đầu ra do script tạo sẽ nằm dưới smartstock/data/processed/
và KHÔNG được commit lên GitHub.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

import pandas as pd

from smartstock.data.scripts.data_collection import load_sales_data
from smartstock.data.scripts.data_cleaning import clean_sales_data

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT = PROJECT_ROOT / "smartstock" / "data" / "processed" / "store1_items20.csv"


def select_store_items(
    df: pd.DataFrame,
    store_id: int,
    item_ids: Sequence[int],
) -> pd.DataFrame:
    """Lọc dữ liệu đã được A1/A2 xác thực, không thay đổi df gốc.

    Raises:
        ValueError: tham số sai, hoặc không có đủ mặt hàng được yêu cầu.
    """
    if isinstance(store_id, bool) or not isinstance(store_id, int) or store_id <= 0:
        raise ValueError("store_id phải là số nguyên dương")
    if not item_ids or any(isinstance(item, bool) or not isinstance(item, int) or item <= 0 for item in item_ids):
        raise ValueError("item_ids phải là danh sách số nguyên dương, không rỗng")
    if len(item_ids) != len(set(item_ids)):
        raise ValueError("item_ids bị trùng")

    required = {"date", "store", "item", "sales"}
    missing_cols = sorted(required - set(df.columns))
    if missing_cols:
        raise ValueError(f"Thiếu cột: {missing_cols}")

    result = df.loc[
        df["store"].eq(store_id) & df["item"].isin(item_ids),
        ["date", "store", "item", "sales"],
    ].copy()
    if result.empty:
        raise ValueError(f"Không có dữ liệu cho cửa hàng {store_id}")

    selected = set(result["item"].unique().tolist())
    missing_items = sorted(set(item_ids) - selected)
    if missing_items:
        raise ValueError(f"Thiếu mặt hàng yêu cầu: {missing_items}")

    result = result.sort_values(["store", "item", "date"]).reset_index(drop=True)
    return result


def run_selection(
    input_path: str | Path | None = None,
    output_path: str | Path = DEFAULT_OUTPUT,
    store_id: int = 1,
    item_ids: Sequence[int] = tuple(range(1, 21)),
) -> dict:
    """A1 đọc -> A2 kiểm tra/làm sạch -> A3 lọc -> ghi file CSV đã xử lý."""
    raw = load_sales_data() if input_path is None else load_sales_data(input_path)
    clean = clean_sales_data(raw)
    selected = select_store_items(clean, store_id, item_ids)
    expected_days = selected["date"].nunique()
    counts = selected.groupby("item")["date"].nunique()
    if not counts.eq(expected_days).all():
        raise ValueError("Thiếu ngày trong một hoặc nhiều mặt hàng sau lọc")
    if len(selected) != expected_days * len(item_ids):
        raise ValueError("Số dòng không khớp số ngày x số mặt hàng")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    selected.to_csv(output_path, index=False, date_format="%Y-%m-%d")
    return {
        "store_id": store_id,
        "items": len(item_ids),
        "rows": len(selected),
        "days_per_item": int(expected_days),
        "min_date": selected["date"].min().strftime("%Y-%m-%d"),
        "max_date": selected["date"].max().strftime("%Y-%m-%d"),
        "output": str(output_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="SmartStock - A3 Data Selection")
    parser.add_argument("--store", type=int, default=1)
    parser.add_argument("--item-start", type=int, default=1)
    parser.add_argument("--item-end", type=int, default=20)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.item_end < args.item_start:
        parser.error("--item-end phải lớn hơn hoặc bằng --item-start")
    import json
    report = run_selection(
        output_path=args.output,
        store_id=args.store,
        item_ids=tuple(range(args.item_start, args.item_end + 1)),
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"A3 PASSED | Selected rows: {report['rows']}")


if __name__ == "__main__":
    main()

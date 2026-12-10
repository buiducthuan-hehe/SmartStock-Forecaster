"""A4 — Chia Train / Validation / Test theo thời gian, không shuffle.

Sử dụng kết quả A3 tại smartstock/data/processed/store1_items20.csv.
Chạy từ thư mục gốc repo:
    python -m smartstock.data.scripts.time_split

Không huấn luyện/chọn mô hình với tập Test nội bộ.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Mapping

import pandas as pd

from smartstock.data.scripts.data_collection import load_sales_data
from smartstock.data.scripts.data_cleaning import clean_sales_data

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROCESSED_DIR = PROJECT_ROOT / "smartstock" / "data" / "processed"
DEFAULT_INPUT = PROCESSED_DIR / "store1_items20.csv"

# Thời gian được thống nhất từ notebook 02_time_split (không chia random).
PERIODS: dict[str, tuple[str, str]] = {
    "train": ("2013-01-01", "2016-12-31"),
    "val": ("2017-01-01", "2017-09-30"),
    "test": ("2017-10-01", "2017-12-31"),
}
FILENAMES: dict[str, str] = {
    "train": "train_2013_2016.csv",
    "val": "val_2017_01_09.csv",
    "test": "test_2017_10_12.csv",
}


def _parse_periods(
    periods: Mapping[str, tuple[str, str]],
) -> dict[str, tuple[pd.Timestamp, pd.Timestamp]]:
    """Xác nhận đủ 3 giai đoạn đúng thứ tự và không chồng lấn."""
    if set(periods) != {"train", "val", "test"}:
        raise ValueError("Phải có đúng ba tập train, val, test")

    parsed: dict[str, tuple[pd.Timestamp, pd.Timestamp]] = {}
    previous_end = None
    for name in ("train", "val", "test"):
        try:
            start_raw, end_raw = periods[name]
            start = pd.to_datetime(start_raw, format="%Y-%m-%d", errors="raise")
            end = pd.to_datetime(end_raw, format="%Y-%m-%d", errors="raise")
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Khoảng thời gian {name} không hợp lệ") from exc
        if start > end:
            raise ValueError(f"{name}: ngày bắt đầu sau ngày kết thúc")
        if previous_end is not None and start != previous_end + pd.Timedelta(days=1):
            raise ValueError(f"{name}: các khoảng thời gian phải liền nhau, không chồng lấn")
        if (end - start).days + 1 < 7:
            raise ValueError(f"{name}: phải có ít nhất 7 ngày cho horizon 7 ngày")
        parsed[name] = (start, end)
        previous_end = end
    return parsed


def split_by_time(
    selected_df: pd.DataFrame,
    periods: Mapping[str, tuple[str, str]] | None = None,
) -> dict[str, pd.DataFrame]:
    """Tạo ba DataFrame theo thời gian, kiểm soát panel đầy đủ.

    * Không làm rò rỉ tương lai: chỉ phân chia dữ liệu THÔ, chưa tạo lag/rolling.
    * Tập Test tách riêng, dành để đánh giá cuối cùng.
    * Không làm thay đổi DataFrame đầu vào.
    """
    dates = _parse_periods(PERIODS if periods is None else periods)

    # Tái sử dụng quy tắc dữ liệu A2: thiếu, âm, trùng, ngày thiếu đều báo lỗi.
    df = clean_sales_data(selected_df)
    first_date = dates["train"][0]
    last_date = dates["test"][1]
    if df["date"].min() != first_date or df["date"].max() != last_date:
        raise ValueError(
            "Dữ liệu đầu vào không khớp giai đoạn Train–Validation–Test đã khai báo"
        )

    result: dict[str, pd.DataFrame] = {}
    all_pairs = set(zip(df["store"], df["item"]))
    for name, (start, end) in dates.items():
        part = df.loc[df["date"].between(start, end)].copy()
        if part.empty:
            raise ValueError(f"{name} bị trống")
        expected_days = (end - start).days + 1
        counts = part.groupby(["store", "item"])["date"].nunique()
        if set(counts.index.tolist()) != all_pairs or not counts.eq(expected_days).all():
            raise ValueError(f"{name}: thiếu mặt hàng hoặc ngày; không thể bàn giao")
        result[name] = part.sort_values(["store", "item", "date"]).reset_index(drop=True)

    if sum(len(part) for part in result.values()) != len(df):
        raise ValueError("Có ngày không thuộc khoảng Train/Validation/Test")
    return result


def _sha256(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def run_time_split(
    input_path: str | Path = DEFAULT_INPUT,
    output_dir: str | Path = PROCESSED_DIR,
    periods: Mapping[str, tuple[str, str]] | None = None,
    expected_store: int = 1,
    expected_items: tuple[int, ...] = tuple(range(1, 21)),
) -> dict:
    """A3 CSV -> A1 + A2 kiểm tra -> A4 split -> CSV + manifest.

    Cho phép đổi phạm vi có chủ đích bằng expected_store / expected_items.
    Không commit các tệp được tạo trong processed/.
    """
    input_path = Path(input_path)
    output_dir = Path(output_dir)
    selected = load_sales_data(input_path)
    if set(selected["store"].unique().tolist()) != {expected_store}:
        raise ValueError("Dữ liệu A3 không khớp cửa hàng dự kiến")
    if set(selected["item"].unique().tolist()) != set(expected_items):
        raise ValueError("Dữ liệu A3 không khớp danh sách mặt hàng dự kiến")

    split = split_by_time(selected, periods=periods)
    ranges = _parse_periods(PERIODS if periods is None else periods)
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "step": "A4_time_split",
        "source": str(input_path),
        "source_sha256": _sha256(input_path),
        "store_id": expected_store,
        "item_ids": sorted(expected_items),
        "total_rows": len(selected),
        "splits": {},
        "note": "Train de hoc, Validation de chon mo hinh, Test chi danh gia cuoi cung.",
    }
    use_default_names = ranges == _parse_periods(PERIODS)
    for name in ("train", "val", "test"):
        start, end = ranges[name]
        filename = (
            FILENAMES[name] if use_default_names
            else f"{name}_{start:%Y%m%d}_{end:%Y%m%d}.csv"
        )
        csv_path = output_dir / filename
        split[name].to_csv(csv_path, index=False, date_format="%Y-%m-%d")
        report["splits"][name] = {
            "rows": len(split[name]),
            "start": start.strftime("%Y-%m-%d"),
            "end": end.strftime("%Y-%m-%d"),
            "file": str(csv_path),
            "sha256": _sha256(csv_path),
        }

    manifest_path = output_dir / "time_split_manifest.json"
    manifest_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    report = run_time_split()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    counts = [report["splits"][name]["rows"] for name in ("train", "val", "test")]
    print(f"A4 PASSED | Train: {counts[0]} | Validation: {counts[1]} | Test: {counts[2]}")


if __name__ == "__main__":
    main()

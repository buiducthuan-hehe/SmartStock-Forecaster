"""A6 — Kiểm thử tích hợp toàn bộ pipeline A1 -> A5 SmartStock.

Chạy từ thư mục gốc repository:
    python -m smartstock.data.scripts.verify_role_a

Dữ liệu đầu vào: smartstock/data/raw_data/train.csv.
Kết quả xử lý: smartstock/data/processed/ (KHÔNG commit).

A6 chỉ sử dụng các hàm công khai của A1–A5; không thay code các bước trước.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from pathlib import Path
from typing import Sequence

import pandas as pd

from smartstock.data.scripts.data_collection import DEFAULT_DATA_PATH, load_sales_data
from smartstock.data.scripts.data_selection import run_selection
from smartstock.data.scripts.time_split import (
    FILENAMES, PERIODS, PROCESSED_DIR, run_time_split,
)
from smartstock.data.scripts.forecast_features import (
    FEATURE_COLUMNS, MODEL_FEATURE_COLUMNS, run_feature_pipeline,
)

SELECTION_NAME = "store1_items20.csv"
FEATURE_NAMES = {"train": "train_features_7d.csv", "val": "val_features_7d.csv"}


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(f"A6 FAILED: {message}")


def _read_json(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Chưa có manifest: {path}")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _verify_hash(path: Path, recorded: str, label: str) -> str:
    actual = sha256_file(path)
    _require(actual == recorded, f"SHA256 không khớp ({label}): {path}")
    return actual


def _verify_feature_rows(
    features: pd.DataFrame,
    *,
    label: str,
    target_data: pd.DataFrame,
    history_data: pd.DataFrame,
    expected_items: int,
) -> None:
    """Kiểm tra schema, horizon, nhãn và lag/rolling tại từng mốc sampled."""
    _require(features.columns.tolist() == FEATURE_COLUMNS, f"Sai schema feature {label}")
    _require("target_sales" not in MODEL_FEATURE_COLUMNS, "Nhãn lọt vào cột đầu vào mô hình")
    _require("origin_date" not in MODEL_FEATURE_COLUMNS, "Ngày origin không phải feature số")
    _require("forecast_date" not in MODEL_FEATURE_COLUMNS, "Ngày đích không phải feature số")
    _require(features[MODEL_FEATURE_COLUMNS].notna().all().all(), f"Feature {label} chứa null")
    _require(features["target_sales"].notna().all(), f"Nhãn {label} chứa null")
    _require(features["horizon"].between(1, 7).all(), f"Sai horizon {label}")
    steps = (features["forecast_date"] - features["origin_date"]).dt.days
    _require(steps.eq(features["horizon"]).all(), f"Sai origin/forecast_date {label}")

    start = pd.Timestamp(PERIODS[label][0])
    end = pd.Timestamp(PERIODS[label][1])
    _require(features["forecast_date"].between(start, end).all(), f"Feature {label} vượt phạm vi")
    _require(
        features[["store", "item"]].drop_duplicates().shape[0] == expected_items,
        f"Feature {label} thiếu cặp store-item",
    )
    grouped = features.groupby(["store", "item", "origin_date"], sort=False)["horizon"]
    _require(grouped.size().eq(7).all(), f"Một số origin {label} thiếu horizon")
    _require(grouped.nunique().eq(7).all(), f"Origin {label} có horizon trùng")

    # Ghép với doanh số đích thực tế trong ĐÚNG phân vùng; đọc Test để xác minh
    # chia tập là an toàn, nhưng tuyệt đối không dùng Test trong tạo feature.
    truth = target_data.rename(columns={"date": "forecast_date", "sales": "sales_true"})
    joined = features.merge(
        truth[["store", "item", "forecast_date", "sales_true"]],
        on=["store", "item", "forecast_date"], how="left", validate="many_to_one",
    )
    _require(joined["sales_true"].notna().all(), f"{label}: có nhãn không thuộc phân vùng")
    _require(joined["sales_true"].eq(joined["target_sales"]).all(), f"{label}: target_sales sai")

    # Kiểm tra cột lag/rolling trên 3 origin đại diện mỗi mặt hàng và h=1,7.
    # Độc lập với hàm make_direct_features, chỉ đọc dữ liệu <= origin_date.
    history_indexed = history_data.set_index(["store", "item", "date"])["sales"]
    origin_dates = sorted(features["origin_date"].unique())
    samples = {origin_dates[0], origin_dates[-1], origin_dates[len(origin_dates) // 2]}
    checked = features.loc[
        features["origin_date"].isin(samples) & features["horizon"].isin([1, 7])
    ]
    for row in checked.itertuples(index=False):
        series = history_indexed.loc[(row.store, row.item)]
        history = series.loc[:row.origin_date].iloc[-28:]
        _require(len(history) == 28, f"{label}: thiếu lịch sử lag 28")
        _require(int(row.lag_1) == int(history.iloc[-1]), f"{label}: lag_1 sai")
        _require(int(row.lag_7) == int(history.iloc[-7]), f"{label}: lag_7 sai")
        _require(int(row.lag_14) == int(history.iloc[-14]), f"{label}: lag_14 sai")
        _require(int(row.lag_28) == int(history.iloc[-28]), f"{label}: lag_28 sai")
        _require(abs(row.rolling_mean_7 - history.iloc[-7:].mean()) < 1e-8,
                 f"{label}: rolling_mean_7 sai")
        _require(abs(row.rolling_mean_28 - history.mean()) < 1e-8,
                 f"{label}: rolling_mean_28 sai")
        _require(row.target_day_of_week == row.forecast_date.dayofweek,
                 f"{label}: sai thứ trong tuần")
        _require(row.target_month == row.forecast_date.month, f"{label}: sai tháng")


def verify_outputs(
    output_dir: str | Path = PROCESSED_DIR,
    *,
    store_id: int = 1,
    item_ids: Sequence[int] = tuple(range(1, 21)),
) -> dict:
    """Kiểm tra các file đã sinh (không sửa); báo lỗi khi file bị thay đổi.

    Không tự tạo lại dữ liệu. Dùng kiểm tra độc lập sau A1–A5 hoặc trong A6.
    """
    output_dir = Path(output_dir)
    names = {"selected": SELECTION_NAME, **FILENAMES, **{f"{k}_features": v for k, v in FEATURE_NAMES.items()}}
    paths = {k: output_dir / v for k, v in names.items()}
    for name, path in paths.items():
        if not path.is_file():
            raise FileNotFoundError(f"Thiếu file {name}: {path}")

    a4 = _read_json(output_dir / "time_split_manifest.json")
    a5 = _read_json(output_dir / "feature_manifest.json")
    _require(a4["store_id"] == store_id and a4["item_ids"] == sorted(item_ids),
             "Cấu hình store/item A4 khác A6")
    _require(a5["horizon_days"] == 7, "A5 không phải dự báo 7 ngày")
    _require(a5["model_feature_columns"] == MODEL_FEATURE_COLUMNS, "Đầu vào mô hình bị thay đổi")
    _require(a5["label_column"] == "target_sales", "Sai tên nhãn")

    files_hash = {name: sha256_file(path) for name, path in paths.items()}
    _require(files_hash["selected"] == a4["source_sha256"], "CSV A3 không khớp manifest A4")
    _require(a4["total_rows"] == len(item_ids) * 1826, "Số dòng A3 trong manifest sai")
    for name in ("train", "val", "test"):
        _require(a4["splits"][name]["start"] == PERIODS[name][0], f"Sai ngày đầu {name}")
        _require(a4["splits"][name]["end"] == PERIODS[name][1], f"Sai ngày cuối {name}")
        _verify_hash(paths[name], a4["splits"][name]["sha256"], name)
    for name in ("train", "val"):
        _verify_hash(paths[f"{name}_features"], a5[name]["sha256"], f"{name} features")

    selected = load_sales_data(paths["selected"])
    split = {name: load_sales_data(paths[name]) for name in ("train", "val", "test")}
    _require(set(selected["store"]) == {store_id}, "Sai cửa hàng trong A3")
    _require(set(selected["item"]) == set(item_ids), "Sai danh sách mặt hàng A3")
    _require(len(selected) == len(item_ids) * 1826, "Sai số dòng A3")
    _require(selected["date"].min() == pd.Timestamp(PERIODS["train"][0]), "Sai ngày đầu A3")
    _require(selected["date"].max() == pd.Timestamp(PERIODS["test"][1]), "Sai ngày cuối A3")
    _require(not selected.duplicated(["store", "item", "date"]).any(), "A3 có khóa trùng")
    _require(not (selected["sales"] < 0).any(), "A3 có doanh số âm")
    _require(not selected.isna().any().any(), "A3 có null")

    for name, frame in split.items():
        start, end = PERIODS[name]
        expected_days = (pd.Timestamp(end) - pd.Timestamp(start)).days + 1
        expected_rows = expected_days * len(item_ids)
        _require(frame["date"].min() == pd.Timestamp(start) and
                 frame["date"].max() == pd.Timestamp(end), f"Sai ngày {name}")
        _require(len(frame) == expected_rows, f"Sai số dòng {name}")
        _require(a4["splits"][name]["rows"] == expected_rows,
                 f"Manifest A4 sai số dòng {name}")
        count = frame.groupby(["store", "item"])["date"].nunique()
        _require(len(count) == len(item_ids) and count.eq(expected_days).all(),
                 f"Thiếu ngày/mặt hàng trong {name}")

    # Mỗi dòng được bảo toàn, các tập không bị xáo trộn/lẫn nhau.
    recombined = pd.concat(split.values(), ignore_index=True)
    key = ["store", "item", "date"]
    _require(len(recombined) == len(selected), "Train+Val+Test không khớp A3")
    pd.testing.assert_frame_equal(
        recombined.sort_values(key).reset_index(drop=True),
        selected.sort_values(key).reset_index(drop=True),
        check_exact=True,
    )

    features = {
        name: pd.read_csv(paths[f"{name}_features"], parse_dates=["origin_date", "forecast_date"])
        for name in ("train", "val")
    }
    # Dùng dữ liệu nguyên bản đã được công bố trong A4 làm nguồn kiểm tra độc lập.
    historical = pd.concat([split["train"], split["val"]], ignore_index=True)
    _verify_feature_rows(features["train"], label="train", target_data=split["train"],
                         history_data=split["train"], expected_items=len(item_ids))
    _verify_feature_rows(features["val"], label="val", target_data=split["val"],
                         history_data=historical, expected_items=len(item_ids))

    expected_train = len(item_ids) * (1461 - 28 - 7 + 1) * 7
    expected_val = len(item_ids) * (273 - 7 + 1) * 7
    _require(len(features["train"]) == expected_train, "Sai số dòng train features")
    _require(len(features["val"]) == expected_val, "Sai số dòng val features")
    _require(a5["train"]["rows"] == expected_train, "Manifest A5 train sai")
    _require(a5["val"]["rows"] == expected_val, "Manifest A5 val sai")

    return {
        "step": "A6_integration_verification",
        "status": "PASSED",
        "store_id": store_id,
        "item_ids": list(item_ids),
        "counts": {
            "selected": int(len(selected)),
            "train": int(len(split["train"])),
            "val": int(len(split["val"])),
            "test": int(len(split["test"])),
            "train_features": int(len(features["train"])),
            "val_features": int(len(features["val"])),
        },
        "file_sha256": files_hash,
        "test_features_generated": False,
        "checks": [
            "schema_and_missing", "manifest_hashes", "exact_split_boundaries",
            "split_row_preservation", "all_items_full_calendar", "7_day_horizons",
            "labels_in_correct_split", "past_only_lags_and_rolling_samples",
            "no_test_features", "no_target_in_model_features",
        ],
    }


def _build_pipeline(raw_path: Path, output_dir: Path, store_id: int, items: tuple[int, ...]) -> dict:
    selection_path = output_dir / SELECTION_NAME
    run_selection(raw_path, selection_path, store_id=store_id, item_ids=items)
    run_time_split(selection_path, output_dir, expected_store=store_id, expected_items=items)
    run_feature_pipeline(
        output_dir / FILENAMES["train"],
        output_dir / FILENAMES["val"],
        output_dir,
    )
    return verify_outputs(output_dir, store_id=store_id, item_ids=items)


def run_role_a_pipeline(
    raw_path: str | Path = DEFAULT_DATA_PATH,
    output_dir: str | Path = PROCESSED_DIR,
    *,
    store_id: int = 1,
    item_ids: Sequence[int] = tuple(range(1, 21)),
    check_repeat: bool = False,
) -> dict:
    """Chạy từ Kaggle CSV A1 đến feature A5 và xác thực tổng thể A6.

    Nếu check_repeat=True: chạy lại trong thư mục tạm, so SHA256 mọi CSV
    để xác nhận kết quả có thể tái tạo, không sửa dữ liệu của người dùng.
    """
    raw_path = Path(raw_path)
    output_dir = Path(output_dir)
    items = tuple(item_ids)
    report = _build_pipeline(raw_path, output_dir, store_id, items)
    report["raw_sha256"] = sha256_file(raw_path)
    if check_repeat:
        with tempfile.TemporaryDirectory(prefix="smartstock_a6_") as temp:
            another = _build_pipeline(raw_path, Path(temp), store_id, items)
        _require(report["file_sha256"] == another["file_sha256"],
                 "Chạy lại từ raw CSV cho kết quả không đồng nhất")
        report["reproduced_same_sha256"] = True
    else:
        report["reproduced_same_sha256"] = "not_checked"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "role_a_verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="SmartStock A6 — Full Pipeline Validation")
    parser.add_argument("--raw", type=Path, default=DEFAULT_DATA_PATH,
                        help="Đường dẫn train.csv gốc (Kaggle)")
    parser.add_argument("--output", type=Path, default=PROCESSED_DIR,
                        help="Thư mục đầu ra (không commit)")
    parser.add_argument("--check-repeat", action="store_true",
                        help="Tùy chọn: chạy lại lần hai để so SHA256")
    args = parser.parse_args()
    report = run_role_a_pipeline(args.raw, args.output, check_repeat=args.check_repeat)
    counts = report["counts"]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("A6 PASSED | "
          f"Selected: {counts['selected']} | "
          f"Train: {counts['train']} | Validation: {counts['val']} | Test: {counts['test']} | "
          f"Train features: {counts['train_features']} | Val features: {counts['val_features']}")


if __name__ == "__main__":
    main()

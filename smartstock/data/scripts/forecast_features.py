"""A5 — Đặc trưng dự báo trực tiếp 1..7 ngày, không nhìn tương lai.

Quy ước: origin_date là cuối ngày vừa có số bán thực tế (as-of).
Tại origin_date, lag_1 = doanh số ngày origin; lag_7 = ngày origin-6;
rolling_mean_7 = trung bình bảy ngày kết thúc tại origin.
Mọi đặc trưng nhu cầu đều được neo ở origin_date, không phải ngày cần dự đoán.

Chạy từ thư mục gốc repo:
    python -m smartstock.data.scripts.forecast_features

Mặc định chỉ xuất TRAIN và VALIDATION; KHÔNG đọc dữ liệu Test.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from smartstock.data.scripts.data_collection import load_sales_data
from smartstock.data.scripts.data_cleaning import clean_sales_data

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROCESSED_DIR = PROJECT_ROOT / "smartstock" / "data" / "processed"
DEFAULT_TRAIN = PROCESSED_DIR / "train_2013_2016.csv"
DEFAULT_VAL = PROCESSED_DIR / "val_2017_01_09.csv"

# Cung cấp cùng dữ liệu cho tất cả mô hình: mỗi hàng là một dự báo 1 horizon.
FEATURE_COLUMNS = [
    "store", "item", "origin_date", "forecast_date", "horizon",
    "target_day_of_week", "target_month", "target_year", "target_is_weekend",
    "lag_1", "lag_7", "lag_14", "lag_28",
    "rolling_mean_7", "rolling_mean_28", "target_sales",
]
MODEL_FEATURE_COLUMNS = [
    "store", "item", "horizon", "target_day_of_week", "target_month",
    "target_year", "target_is_weekend", "lag_1", "lag_7", "lag_14",
    "lag_28", "rolling_mean_7", "rolling_mean_28",
]


def make_direct_features(
    df: pd.DataFrame,
    target_start: str | pd.Timestamp,
    target_end: str | pd.Timestamp,
    *,
    horizon: int = 7,
    min_history: int = 28,
) -> pd.DataFrame:
    """Tạo dữ liệu supervised cho dự báo trực tiếp horizon=1..7 ngày.

    - Một sample gồm lịch sử trước/đến origin_date, lịch cho ngày cần dự báo,
      horizon và target_sales (nhãn, KHÔNG phải feature đầu vào).
    - Chỉ giữ các origin có đủ *toàn bộ* 7 ngày đích thuộc target interval.
    - Có thể dùng doanh số thực tế các ngày Validation *trước origin* khi
      đánh giá rolling-origin; không dùng ngày tương lai để làm đặc trưng.
    - Không nhận tập Test ở quy trình mặc định (run_feature_pipeline).
    """
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        raise ValueError("horizon phải là số nguyên dương")
    if isinstance(min_history, bool) or not isinstance(min_history, int) or min_history < 28:
        raise ValueError("min_history phải >= 28 để có lag_28")
    try:
        start = pd.to_datetime(target_start, format="%Y-%m-%d", errors="raise").normalize()
        end = pd.to_datetime(target_end, format="%Y-%m-%d", errors="raise").normalize()
    except (TypeError, ValueError) as exc:
        raise ValueError("target_start/target_end phải là ngày hợp lệ") from exc
    if start > end:
        raise ValueError("target_start phải <= target_end")
    if (end - start).days + 1 < horizon:
        raise ValueError("Khoảng ngày đích ngắn hơn horizon")

    cleaned = clean_sales_data(df)
    # A2 đã kiểm tra panel có đủ từng ngày cho từng store-item.
    # Không dùng sale tại forecast_date để tạo bất cứ cột feature nào.
    rows: list[tuple] = []
    first_origin = start - pd.Timedelta(days=1)
    last_origin = end - pd.Timedelta(days=horizon)

    for (store, item), group in cleaned.groupby(["store", "item"], sort=True):
        g = group.sort_values("date").reset_index(drop=True)
        dates = g["date"].tolist()
        sales = g["sales"].tolist()
        if dates[0] > start or dates[-1] < end:
            raise ValueError(f"Chuỗi ({store}, {item}) không bao trùm khoảng đích")

        for i in range(min_history - 1, len(g) - horizon):
            origin = dates[i]
            if origin < first_origin or origin > last_origin:
                continue
            # 28 quan sát kết thúc ngay tại origin, KHÔNG lấy future targets.
            past = sales[i - 27 : i + 1]
            lag1, lag7, lag14, lag28 = past[-1], past[-7], past[-14], past[-28]
            mean7 = sum(past[-7:]) / 7
            mean28 = sum(past) / 28
            for h in range(1, horizon + 1):
                target_idx = i + h
                target_date = dates[target_idx]
                if target_date != origin + pd.Timedelta(days=h):
                    raise ValueError("Thiếu ngày trong chuỗi, không thể tạo horizon an toàn")
                rows.append((
                    int(store), int(item), origin, target_date, h,
                    target_date.dayofweek, target_date.month, target_date.year,
                    int(target_date.dayofweek >= 5),
                    lag1, lag7, lag14, lag28, mean7, mean28,
                    sales[target_idx],
                ))

    if not rows:
        raise ValueError("Không tạo được sample: cần tối thiểu 28 ngày lịch sử và đủ horizon")
    result = pd.DataFrame.from_records(rows, columns=FEATURE_COLUMNS)
    assert result["forecast_date"].between(start, end).all()
    return result.sort_values(["store", "item", "origin_date", "horizon"]).reset_index(drop=True)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_feature_pipeline(
    train_path: str | Path = DEFAULT_TRAIN,
    val_path: str | Path = DEFAULT_VAL,
    output_dir: str | Path = PROCESSED_DIR,
) -> dict:
    """Chỉ A4 Train/Val -> bảng A5 Train/Val; không đọc Test.

    Validation dùng Train + phần Validation đã quan sát trước origin;
    ví dụ dự báo 2017-01-01..07 tại origin 2016-12-31.
    """
    train_path, val_path, output_dir = Path(train_path), Path(val_path), Path(output_dir)
    train = load_sales_data(train_path)
    val = load_sales_data(val_path)
    if train["date"].max() != pd.Timestamp("2016-12-31") or train["date"].min() != pd.Timestamp("2013-01-01"):
        raise ValueError("Train không khớp ranh giới A4 2013–2016")
    if val["date"].min() != pd.Timestamp("2017-01-01") or val["date"].max() != pd.Timestamp("2017-09-30"):
        raise ValueError("Validation không khớp ranh giới A4 01–09/2017")
    train_pairs = set(zip(train["store"], train["item"]))
    val_pairs = set(zip(val["store"], val["item"]))
    if train_pairs != val_pairs:
        raise ValueError("Train và Validation có danh sách store-item khác nhau")

    train_features = make_direct_features(
        train, target_start="2013-01-01", target_end="2016-12-31"
    )
    history_for_val = pd.concat([train, val], ignore_index=True)
    val_features = make_direct_features(
        history_for_val, target_start="2017-01-01", target_end="2017-09-30"
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    train_csv = output_dir / "train_features_7d.csv"
    val_csv = output_dir / "val_features_7d.csv"
    for data, path in ((train_features, train_csv), (val_features, val_csv)):
        data.to_csv(path, index=False, date_format="%Y-%m-%d")
    manifest = {
        "step": "A5_direct_features",
        "horizon_days": 7,
        "required_history_days": 28,
        "model_feature_columns": MODEL_FEATURE_COLUMNS,
        "label_column": "target_sales",
        "note": "Validation la rolling-origin: moi origin chi dung doanh so da quan sat truoc origin; khong doc Test.",
        "train": {"rows": len(train_features), "file": str(train_csv), "sha256": _sha256(train_csv)},
        "val": {"rows": len(val_features), "file": str(val_csv), "sha256": _sha256(val_csv)},
    }
    (output_dir / "feature_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    report = run_feature_pipeline()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"A5 PASSED | Train samples: {report['train']['rows']} | Validation samples: {report['val']['rows']}")


if __name__ == "__main__":
    main()

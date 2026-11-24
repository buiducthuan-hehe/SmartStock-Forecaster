"""C2: LightGBM dự báo 7 ngày; dữ liệu và đánh giá dùng module của B.

Điểm chạy thống nhất: python -m smartstock.scripts.training --model lightgbm ...
Lệnh cũ vẫn được hỗ trợ: python -m smartstock.model.algorithms.lightgbm_model ...
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.evaluation import (
    KEY_LONG,
    align_to_reference,
    build_reference,
    evaluate_long,
    make_rolling_origin_frame,
    standardize_prediction_long,
)
# Tái xuất để test/code cũ của nhóm không bị vỡ import.
from smartstock.model.features import (
    LAGS,
    ROLLS,
    MODEL_FEATURES,
    make_origin_features,
    make_model_frame,
)

MODEL_NAME = "LightGBM"


def train_and_predict(
    train: pd.DataFrame,
    val: pd.DataFrame,
    val_features: pd.DataFrame,
    n_estimators: int = 180,
) -> tuple[LGBMRegressor, pd.DataFrame, int]:
    """Fit CHI tren Train; du bao dung grid Validation cua Role B."""
    if n_estimators < 1:
        raise ValueError("n_estimators phai >= 1")
    train = train.copy()
    val = val.copy()
    train["date"] = pd.to_datetime(train["date"])
    val["date"] = pd.to_datetime(val["date"])
    if train.empty or val.empty or train["date"].max() >= val["date"].min():
        raise ValueError("Train/Validation phai tach rieng theo thoi gian")

    # Dau vao train: chi nhan training labels co target_date NAM TRONG Train.
    first_origin = train["date"].min() + pd.Timedelta(days=27)
    train_grid = make_rolling_origin_frame(
        train, first_origin=first_origin, last_date=train["date"].max(), horizon=7
    )
    train_x = make_model_frame(train, train_grid)
    train_y = pd.to_numeric(train_grid["target_sales"], errors="raise").to_numpy(float)
    if not np.isfinite(train_y).all():
        raise ValueError("Nhãn Train chua NaN/Inf")

    model = LGBMRegressor(
        objective="regression", n_estimators=n_estimators, learning_rate=0.05,
        num_leaves=31, min_child_samples=20, random_state=42, n_jobs=2,
        verbosity=-1,
    )
    model.fit(train_x[MODEL_FEATURES], train_y)

    # Val history co the su dung gia tri da quan sat TRUOC/TAI origin_date.
    # KHONG fit lai tren Val, va KHONG dua target_sales vao MODEL_FEATURES.
    val_x = make_model_frame(pd.concat([train, val], ignore_index=True), val_features)
    values = np.clip(model.predict(val_x[MODEL_FEATURES]), 0, None)
    pred = val_x[["store", "item", "origin_date", "forecast_date", "horizon"]].copy()
    pred = pred.rename(columns={"item": "item_id"})
    pred["model_name"] = MODEL_NAME
    pred["predicted_sales"] = values
    return model, standardize_prediction_long(pred), len(train_grid)


def run_lightgbm(
    kaggle_train: str | Path | None = None,
    source: str = "auto",
    out_dir: str | Path | None = None,
    n_estimators: int = 180,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Chay C2, xuat schema chung va MAE/WAPE theo evaluation.py cua B."""
    splits = data_access.load_splits(
        include_test=False, kaggle_train=kaggle_train, source=source
    )
    _, pred_long, n_train = train_and_predict(
        splits.train, splits.val, splits.val_features, n_estimators=n_estimators
    )
    ref = build_reference(splits.val_features)
    aligned = align_to_reference(pred_long, ref)
    overall = evaluate_long(aligned)["overall"]
    out = Path(out_dir) if out_dir is not None else data_access.PROCESSED_DIR
    out.mkdir(parents=True, exist_ok=True)
    pred_path = out / "role_c_lightgbm_predictions.csv"
    pred_long.sort_values(KEY_LONG).to_csv(pred_path, index=False)
    print(f"C2 PASSED | Training samples: {n_train} | Validation: {len(pred_long)}")
    print(overall.to_string(index=False))
    print(f"Predictions: {pred_path}")
    return pred_long, overall


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Role C2: LightGBM forecast 7 ngay")
    parser.add_argument("--source", default="auto", choices=["auto", "role_a", "kaggle"])
    parser.add_argument("--kaggle-train", help="Duong dan train.csv Kaggle")
    parser.add_argument("--out-dir", help="Thu muc dau ra; mac dinh data/processed")
    parser.add_argument("--n-estimators", type=int, default=180)
    args = parser.parse_args(argv)
    run_lightgbm(args.kaggle_train, args.source, args.out_dir, args.n_estimators)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

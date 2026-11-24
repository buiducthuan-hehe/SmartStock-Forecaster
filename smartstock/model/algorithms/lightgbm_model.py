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


def fit_lightgbm(
    history: pd.DataFrame,
    n_estimators: int = 180,
) -> tuple[LGBMRegressor, int]:
    """Fit model using ONLY the sales history explicitly supplied by caller.

    Every training target and every feature is from `history`; no future Test
    rows are loaded here. C2 calls this with Train only; C5 calls it with
    Train+Validation after model selection has been frozen.
    """
    if n_estimators < 1:
        raise ValueError("n_estimators phai >= 1")
    if not {"store", "item", "date", "sales"}.issubset(history.columns):
        raise ValueError("History thieu store/item/date/sales")
    data = history[["store", "item", "date", "sales"]].copy()
    data["date"] = pd.to_datetime(data["date"], errors="raise")
    if data.empty or data["date"].isna().any():
        raise ValueError("History rong hoac date khong hop le")
    first_origin = data["date"].min() + pd.Timedelta(days=27)
    last_date = data["date"].max()
    if first_origin + pd.Timedelta(days=7) > last_date:
        raise ValueError("History can it nhat 35 ngay de train 7 horizons")

    train_grid = make_rolling_origin_frame(
        data, first_origin=first_origin, last_date=last_date, horizon=7
    )
    train_x = make_model_frame(data, train_grid)
    train_y = pd.to_numeric(train_grid["target_sales"], errors="raise").to_numpy(float)
    if not np.isfinite(train_y).all() or (train_y < 0).any():
        raise ValueError("Nhan Train chua sales khong hop le")
    model = LGBMRegressor(
        objective="regression", n_estimators=n_estimators, learning_rate=0.05,
        num_leaves=31, min_child_samples=20, random_state=42, n_jobs=2,
        verbosity=-1,
    )
    model.fit(train_x[MODEL_FEATURES], train_y)
    return model, len(train_grid)


def train_and_predict(
    train: pd.DataFrame,
    val: pd.DataFrame,
    val_features: pd.DataFrame,
    n_estimators: int = 180,
) -> tuple[LGBMRegressor, pd.DataFrame, int]:
    """Fit only on Train; forecast exact Validation grid of Role B."""
    train = train.copy()
    val = val.copy()
    train["date"] = pd.to_datetime(train["date"])
    val["date"] = pd.to_datetime(val["date"])
    if train.empty or val.empty or train["date"].max() >= val["date"].min():
        raise ValueError("Train/Validation phai tach rieng theo thoi gian")

    model, n_train = fit_lightgbm(train, n_estimators=n_estimators)
    # Values through each origin are known. None after an origin is a feature.
    val_x = make_model_frame(pd.concat([train, val], ignore_index=True), val_features)
    values = np.clip(model.predict(val_x[MODEL_FEATURES]), 0, None)
    pred = val_x[["store", "item", "origin_date", "forecast_date", "horizon"]].copy()
    pred = pred.rename(columns={"item": "item_id"})
    pred["model_name"] = MODEL_NAME
    pred["predicted_sales"] = values
    return model, standardize_prediction_long(pred), n_train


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

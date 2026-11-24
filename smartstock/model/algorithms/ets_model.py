"""Role C3: Holt-Winters additive seasonal ETS(A,A,A), rolling 7-day forecast.

Fit coefficients on Train only. Update its level, trend, and weekday seasonal states
with observations that have actually occurred through each origin_date.
No refitting on Validation and no use of future target_sales as a feature.

Run from repository root:
    python -m smartstock.model.algorithms.ets_model --source kaggle --kaggle-train PATH_TO_TRAIN_CSV
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.evaluation import (
    KEY_LONG,
    align_to_reference,
    build_reference,
    evaluate_long,
    standardize_prediction_long,
)

SEASONAL_PERIODS = 7
MODEL_NAME = "ETS"
GRID_COLUMNS = ["store", "item", "origin_date", "forecast_date", "horizon"]


@dataclass
class ETSState:
    """State of ETS with weekly additive seasonality at last observed date."""
    level: float
    trend: float
    seasonal: list[float]  # most recent 7 seasonal states, in time order
    alpha: float
    beta: float
    gamma: float

    def forecast(self, horizon: int = 7) -> np.ndarray:
        """Predict without seeing any post-origin observations."""
        if not 1 <= horizon <= SEASONAL_PERIODS:
            raise ValueError("horizon phai nam trong 1..7")
        h = np.arange(1, horizon + 1, dtype=float)
        return np.maximum(0.0, self.level + h * self.trend + np.asarray(self.seasonal[:horizon]))

    def update(self, sale: float) -> None:
        """Causal Holt-Winters update after the actual sale becomes known."""
        if not np.isfinite(sale) or sale < 0:
            raise ValueError("sales phai la so khong am va huu han")
        old_level, old_trend = self.level, self.trend
        old_season = self.seasonal.pop(0)
        predicted_level = old_level + old_trend
        new_level = self.alpha * (sale - old_season) + (1 - self.alpha) * predicted_level
        new_trend = self.beta * (new_level - old_level) + (1 - self.beta) * old_trend
        new_season = self.gamma * (sale - predicted_level) + (1 - self.gamma) * old_season
        self.level = float(new_level)
        self.trend = float(new_trend)
        self.seasonal.append(float(new_season))


def fit_item_ets(training_sales: np.ndarray) -> ETSState:
    """Estimate smoothing parameters and initial state from Train only.

    Fit one ETS(A,A,A) per item, not thousands of fits per rolling origin.
    statsmodels returns the final level, trend and 7 seasonal states.
    """
    series = np.asarray(training_sales, dtype=float)
    if len(series) < 2 * SEASONAL_PERIODS:
        raise ValueError("ETS can it nhat 14 ngay de uoc luong mua vu hang tuan")
    if not np.isfinite(series).all() or (series < 0).any():
        raise ValueError("Train co sales khong hop le")
    fitted = ExponentialSmoothing(
        series,
        trend="add",
        seasonal="add",
        seasonal_periods=SEASONAL_PERIODS,
        initialization_method="estimated",
    ).fit(optimized=True, use_brute=False)
    params = fitted.params
    state = ETSState(
        level=float(fitted.level[-1]),
        trend=float(fitted.trend[-1]),
        seasonal=[float(x) for x in fitted.season[-SEASONAL_PERIODS:]],
        alpha=float(params["smoothing_level"]),
        beta=float(params["smoothing_trend"]),
        gamma=float(params["smoothing_seasonal"]),
    )
    fields = [state.level, state.trend, state.alpha, state.beta, state.gamma, *state.seasonal]
    if not np.isfinite(fields).all():
        raise ValueError("ETS tao ra tham so hoac trang thai khong huu han")
    return state


def _validate_daily(frame: pd.DataFrame, label: str) -> pd.DataFrame:
    required = {"store", "item", "date", "sales"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"{label} thieu cot: {sorted(missing)}")
    out = frame[["store", "item", "date", "sales"]].copy()
    out["date"] = pd.to_datetime(out["date"], errors="raise")
    out["sales"] = pd.to_numeric(out["sales"], errors="raise")
    if out.empty or out.isna().any().any() or (out["sales"] < 0).any():
        raise ValueError(f"{label} rong hoac co gia tri bat hop le")
    if out.duplicated(["store", "item", "date"]).any():
        raise ValueError(f"{label} trung ngay/store/item")
    out = out.sort_values(["store", "item", "date"]).reset_index(drop=True)
    for _, group in out.groupby(["store", "item"], sort=False):
        if group["date"].diff().iloc[1:].ne(pd.Timedelta(days=1)).any():
            raise ValueError(f"{label} khuyet ngay trong chuoi cua item")
    return out


def train_and_predict(
    train: pd.DataFrame,
    val: pd.DataFrame,
    val_features: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit ETS on Train; predict each Validation origin (strictly causal).

    Returns:
      - Long-form prediction compatible with Role B's comparison.
      - Parameter summary for 20 item models (no test data used).
    """
    train = _validate_daily(train, "Train")
    val = _validate_daily(val, "Validation")
    if train["date"].max() + pd.Timedelta(days=1) != val["date"].min():
        raise ValueError("Train/Validation phai noi tiep nhau theo ngay")
    grid_missing = set(GRID_COLUMNS) - set(val_features.columns)
    if grid_missing:
        raise ValueError(f"Validation grid thieu cot: {sorted(grid_missing)}")
    grid = val_features[GRID_COLUMNS].copy()
    grid["origin_date"] = pd.to_datetime(grid["origin_date"])
    grid["forecast_date"] = pd.to_datetime(grid["forecast_date"])
    grid["horizon"] = pd.to_numeric(grid["horizon"], errors="raise").astype(int)
    if grid.empty or grid.isna().any().any():
        raise ValueError("Validation grid rong hoac bi thieu")
    if not grid["horizon"].between(1, SEASONAL_PERIODS).all():
        raise ValueError("Horizon khong hop le")
    if not ((grid["forecast_date"] - grid["origin_date"]).dt.days == grid["horizon"]).all():
        raise ValueError("forecast_date phai bang origin_date + horizon")
    if grid.duplicated(GRID_COLUMNS).any():
        raise ValueError("Grid du bao co khoa trung")
    if grid["origin_date"].min() < train["date"].max():
        raise ValueError("Validation origin som hon ngay cuoi Train")
    if grid["origin_date"].max() >= val["date"].max():
        raise ValueError("Validation origin vuot qua du lieu da quan sat")

    by_train = train.groupby(["store", "item"], sort=True)
    by_val = val.groupby(["store", "item"], sort=True)
    available = set(by_train.groups)
    requested = set(zip(grid["store"], grid["item"]))
    if requested - available or requested - set(by_val.groups):
        raise ValueError("Grid chua item/store khong co trong Train hoac Validation")

    parts: list[pd.DataFrame] = []
    params: list[dict] = []
    for key, subgrid in grid.groupby(["store", "item"], sort=True):
        item_train = by_train.get_group(key).sort_values("date")
        item_val = by_val.get_group(key).sort_values("date")
        if item_val["date"].iloc[0] != item_train["date"].iloc[-1] + pd.Timedelta(days=1):
            raise ValueError(f"Item {key} co khoang trong Train/Validation")
        state = fit_item_ets(item_train["sales"].to_numpy(float))
        params.append({
            "store": key[0], "item": key[1], "smoothing_level": state.alpha,
            "smoothing_trend": state.beta, "smoothing_seasonal": state.gamma,
            "seasonal_periods": SEASONAL_PERIODS,
        })
        sales_by_date = dict(zip(item_val["date"], item_val["sales"]))
        current_date = item_train["date"].iloc[-1]
        frames = []
        for origin, group in subgrid.groupby("origin_date", sort=True):
            # At each origin, reveal observed sales only through that day.
            while current_date < origin:
                current_date += pd.Timedelta(days=1)
                if current_date not in sales_by_date:
                    raise ValueError(f"Khong co sales den origin={current_date.date()} cua item {key}")
                state.update(float(sales_by_date[current_date]))
            # Forecast without reading target_sales; known future truth isn't used.
            future = state.forecast()
            piece = group[GRID_COLUMNS].copy()
            piece["predicted_sales"] = future[piece["horizon"].to_numpy(int) - 1]
            frames.append(piece)
        parts.append(pd.concat(frames, ignore_index=True))

    pred = pd.concat(parts, ignore_index=True).rename(columns={"item": "item_id"})
    pred["model_name"] = MODEL_NAME
    pred = standardize_prediction_long(pred)
    return pred.sort_values(KEY_LONG).reset_index(drop=True), pd.DataFrame(params)


def run_ets(
    kaggle_train: str | Path | None = None,
    source: str = "auto",
    out_dir: str | Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train C3 and export 37,380 predictions + metrics matching Role B."""
    splits = data_access.load_splits(include_test=False, kaggle_train=kaggle_train, source=source)
    pred_long, fitted_params = train_and_predict(splits.train, splits.val, splits.val_features)
    reference = build_reference(splits.val_features)
    aligned = align_to_reference(pred_long, reference)
    overall = evaluate_long(aligned)["overall"]
    out = Path(out_dir) if out_dir is not None else data_access.PROCESSED_DIR
    out.mkdir(parents=True, exist_ok=True)
    prediction_file = out / "role_c_ets_predictions.csv"
    pred_long.to_csv(prediction_file, index=False)
    fitted_params.to_csv(out / "role_c_ets_train_params.csv", index=False)
    print(f"C3 PASSED | Trained series: {len(fitted_params)} | Validation: {len(pred_long)}")
    print(overall.to_string(index=False))
    print(f"Predictions: {prediction_file}")
    return pred_long, overall


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Role C3: Holt-Winters ETS 7-day forecast")
    parser.add_argument("--source", default="auto", choices=["auto", "role_a", "kaggle"])
    parser.add_argument("--kaggle-train", help="Kaggle train.csv path")
    parser.add_argument("--out-dir", help="Output directory (default: data/processed)")
    args = parser.parse_args(argv)
    run_ets(args.kaggle_train, args.source, args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

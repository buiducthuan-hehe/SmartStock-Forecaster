"""Tạo các đặc trưng tại thời điểm chốt dự báo (origin_date).

Đây là đặc trưng *phục vụ LightGBM*, không sửa pipeline dữ liệu của A.
Dữ liệu đến từ ngày origin trở về trước; target_sales không phải đặc trưng.
"""
from __future__ import annotations

import pandas as pd

LAGS = (1, 7, 14, 28)
ROLLS = (7, 28)
MODEL_FEATURES = [
    "store", "item", "horizon", "origin_day_of_week", "target_day_of_week",
    "target_month", "target_day_of_year", "lag_1", "lag_7", "lag_14",
    "lag_28", "rolling_mean_7", "rolling_mean_28",
]


def make_origin_features(history: pd.DataFrame) -> pd.DataFrame:
    """Tinh feature tai *origin_date*, khong su dung sales sau origin.

    lag_1 = sales tai origin; lag_7 = sales tai origin - 6 ngay.
    Tat ca rolling mean chi bao gom ngay origin va nhung ngay truoc do.
    """
    required = {"store", "item", "date", "sales"}
    missing = required - set(history.columns)
    if missing:
        raise ValueError(f"History thieu cot: {sorted(missing)}")
    h = history[["store", "item", "date", "sales"]].copy()
    h["date"] = pd.to_datetime(h["date"], errors="raise")
    h["sales"] = pd.to_numeric(h["sales"], errors="raise")
    if h.empty or h[["store", "item", "date", "sales"]].isna().any().any():
        raise ValueError("History trong hoac co gia tri thieu")
    if (h["sales"] < 0).any() or h.duplicated(["store", "item", "date"]).any():
        raise ValueError("History co sales am hoac trung khoa")
    h = h.sort_values(["store", "item", "date"]).reset_index(drop=True)
    grouped = h.groupby(["store", "item"], sort=False)["sales"]
    for lag in LAGS:
        # So voi ngay target dau tien (origin+1), lag_1 = origin.
        h[f"lag_{lag}"] = grouped.shift(lag - 1)
    for window in ROLLS:
        h[f"rolling_mean_{window}"] = grouped.transform(
            lambda sales: sales.rolling(window, min_periods=window).mean()
        )
    # Khong cho phep cac ngay khuyet duoc xem nhu ngay lien tiep.
    gap = h.groupby(["store", "item"], sort=False)["date"].diff()
    if gap.dropna().ne(pd.Timedelta(days=1)).any():
        raise ValueError("Lich su cua it nhat mot mat hang co ngay khuyet")
    return h.drop(columns="sales").rename(columns={"date": "origin_date"})


def make_model_frame(history: pd.DataFrame, forecast_grid: pd.DataFrame) -> pd.DataFrame:
    """Gan feature tu origin vao grid forecast; bo qua target_sales khi tao X."""
    required = {"store", "item", "origin_date", "forecast_date", "horizon"}
    missing = required - set(forecast_grid.columns)
    if missing:
        raise ValueError(f"Grid du bao thieu cot: {sorted(missing)}")
    grid = forecast_grid[["store", "item", "origin_date", "forecast_date", "horizon"]].copy()
    grid["origin_date"] = pd.to_datetime(grid["origin_date"])
    grid["forecast_date"] = pd.to_datetime(grid["forecast_date"])
    grid["horizon"] = pd.to_numeric(grid["horizon"], errors="raise").astype(int)
    if not grid["horizon"].between(1, 7).all() or not (
        (grid["forecast_date"] - grid["origin_date"]).dt.days == grid["horizon"]
    ).all():
        raise ValueError("Horizon hoac khoang cach thoi gian khong hop le")
    if grid.duplicated(["store", "item", "origin_date", "horizon"]).any():
        raise ValueError("Grid du bao co khoa bi trung")
    origin = make_origin_features(history)
    grid = grid.merge(origin, on=["store", "item", "origin_date"], how="left", validate="many_to_one")
    grid["origin_day_of_week"] = grid["origin_date"].dt.dayofweek
    grid["target_day_of_week"] = grid["forecast_date"].dt.dayofweek
    grid["target_month"] = grid["forecast_date"].dt.month
    grid["target_day_of_year"] = grid["forecast_date"].dt.dayofyear
    if grid[MODEL_FEATURES].isna().any().any():
        raise ValueError("Thieu lich su du 28 ngay tai mot so origin")
    return grid

"""C6: inference service for a saved C5 LightGBM model (no training here).

Stable output schema compatible with Role B and downstream inventory modules:
store, item_id, origin_date, forecast_date, horizon, predicted_sales, model_name.

This demonstration deliberately pins the forecast origin to the saved model's
training cutoff, 2017-09-30 for lightgbm_v1. Test sales are never provided as
features. Real-time forecasting needs new sales data and a new model version.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from smartstock.model.algorithms.evaluation import (
    KEY_LONG, standardize_prediction_long,
)
from smartstock.model.features import MODEL_FEATURES, make_model_frame
from smartstock.model.model_registry import DEFAULT_VERSION, load_model_bundle

OUTPUT_COLUMNS = [
    "store", "item_id", "origin_date", "forecast_date", "horizon",
    "predicted_sales", "model_name",
]


def predict_7days(
    history: pd.DataFrame,
    *,
    model_dir: str | Path | None = None,
    version: str = DEFAULT_VERSION,
    store_id: int | None = None,
    item_ids: Iterable[int] | None = None,
    origin_date: str | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Forecast the next seven days using ONLY history through origin_date.

    The versioned model MUST have been fitted with data ending at origin_date.
    By pinning origin_date to the model metadata, this function prevents
    accidentally consuming held-out Test labels in the current demo.

    No target_sales/actual_sales appears in output or predictor features.
    """
    model, metadata = load_model_bundle(model_dir=model_dir, version=version)
    if metadata.get("horizon_days") != 7:
        raise ValueError("Model metadata khong co horizon_days=7")
    cutoff_raw = metadata.get("trained_through")
    if not isinstance(cutoff_raw, str):
        raise ValueError("Model metadata thieu trained_through")
    cutoff = pd.Timestamp(cutoff_raw)
    origin = cutoff if origin_date is None else pd.Timestamp(origin_date)
    if origin != cutoff:
        raise ValueError(
            "Origin khac trained_through cua model da khoa. "
            "Can huan luyen va luu model phien ban moi de du bao moc moi."
        )

    stores = [int(x) for x in metadata.get("stores", [])]
    available_items = [int(x) for x in metadata.get("items", [])]
    if not stores or not available_items or len(set(available_items)) != len(available_items):
        raise ValueError("Model metadata thieu scope stores/items hoac bi trung")
    if store_id is None:
        if len(stores) != 1:
            raise ValueError("Model co nhieu stores, phai chon store_id")
        store = stores[0]
    else:
        store = int(store_id)
        if store not in stores:
            raise ValueError("store_id khong thuoc scope model")
    items = sorted(available_items if item_ids is None else [int(x) for x in item_ids])
    if not items or len(items) != len(set(items)) or not set(items).issubset(available_items):
        raise ValueError("item_ids phai khong rong, khong trung, va thuoc scope model")

    required = {"store", "item", "date", "sales"}
    if not isinstance(history, pd.DataFrame) or not required.issubset(history.columns):
        raise ValueError("History phai la DataFrame co store,item,date,sales")
    scoped = history.loc[
        history["store"].eq(store) & history["item"].isin(items),
        ["store", "item", "date", "sales"],
    ].copy()
    if scoped.empty:
        raise ValueError("Khong tim thay history cho store/items da chon")
    scoped["date"] = pd.to_datetime(scoped["date"], errors="raise")
    scoped["sales"] = pd.to_numeric(scoped["sales"], errors="raise")
    if scoped["date"].isna().any() or scoped["sales"].isna().any():
        raise ValueError("History co ngay hoac sales bi thieu")
    if not np.isfinite(scoped["sales"].to_numpy(dtype=float)).all():
        raise ValueError("History chua sales khong huu han")
    if (scoped["date"] > origin).any():
        raise ValueError("History chua ngay sau origin (co nguy co dung Test/leakage)")
    if set(scoped["item"].astype(int).unique()) != set(items):
        raise ValueError("History thieu mot so item duoc yeu cau")
    if any(group["date"].max() != origin for _, group in scoped.groupby("item")):
        raise ValueError("Moi item phai co sales moi nhat tai origin_date")

    grid = pd.DataFrame(
        [
            (store, item, origin, origin + pd.Timedelta(days=step), step)
            for item in items for step in range(1, 8)
        ],
        columns=["store", "item", "origin_date", "forecast_date", "horizon"],
    )
    features = make_model_frame(scoped, grid)
    predicted = np.asarray(model.predict(features[MODEL_FEATURES]), dtype=float)
    if predicted.shape != (len(grid),) or not np.isfinite(predicted).all():
        raise ValueError("Model tra ve du bao sai kich thuoc hoac NaN/Inf")
    # Forecasts stay continuous-valued here. Inventory simulation may round later.
    predicted = np.maximum(predicted, 0.0)
    output = grid.rename(columns={"item": "item_id"})
    output["predicted_sales"] = predicted
    output["model_name"] = "LightGBM"
    output = standardize_prediction_long(output)[OUTPUT_COLUMNS]
    output = output.sort_values(KEY_LONG).reset_index(drop=True)
    if len(output) != len(items) * 7:
        raise ValueError("So du bao khong bang so item x 7")
    return output

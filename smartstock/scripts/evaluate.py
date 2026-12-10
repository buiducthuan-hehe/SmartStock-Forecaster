"""Final rolling-origin evaluation for all four forecasting methods."""

import numpy as np
import pandas as pd

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.final_test import (
    build_test_features,
    run_final_test,
    LOCK_NAME,
)
from smartstock.model.algorithms.ets_model import (
    train_and_predict as predict_ets,
)
from smartstock.model.features import (
    MODEL_FEATURES,
    make_model_frame,
)
from smartstock.model.model_registry import load_model_bundle


def main():
    out = data_access.PROCESSED_DIR

    if (out / LOCK_NAME).exists():
        raise RuntimeError("Final Test already evaluated.")

    model, metadata = load_model_bundle()

    if metadata["trained_through"] != data_access.VAL_END:
        raise ValueError("Unexpected model training cutoff.")

    splits = data_access.load_splits(
        include_test=True,
        source="role_a",
    )

    train_val = pd.concat(
        [splits.train, splits.val],
        ignore_index=True,
    )

    history = pd.concat(
        [train_val, splits.test],
        ignore_index=True,
    )

    grid = build_test_features(splits)

    print("=== FINAL TEST EVALUATION ===")
    print("Model:", metadata["version"])
    print("Test rows:", len(splits.test))
    print("Forecast samples per model:", len(grid))

    # LightGBM: use frozen model, no retraining.
    print("\n[1/3] Predicting LightGBM...")

    x = make_model_frame(history, grid)

    lightgbm = x[
        ["store", "item", "origin_date",
         "forecast_date", "horizon"]
    ].copy()

    lightgbm = lightgbm.rename(
        columns={"item": "item_id"}
    )

    lightgbm["model_name"] = "LightGBM"

    lightgbm["predicted_sales"] = np.clip(
        model.predict(x[MODEL_FEATURES]),
        0,
        None,
    )

    lightgbm_path = out / "test_lightgbm_predictions.csv"

    lightgbm.to_csv(lightgbm_path, index=False)

    # ETS: refit on Train + Validation only.
    print("\n[2/3] Predicting ETS...")

    ets, params = predict_ets(
        train_val,
        splits.test,
        grid,
    )

    ets_path = out / "test_ets_predictions.csv"

    ets.to_csv(ets_path, index=False)

    params.to_csv(
        out / "test_ets_train_params.csv",
        index=False,
    )

    # Existing evaluator generates both baselines.
    print("\n[3/3] Evaluating all four methods...")

    run_final_test(
        prediction_files=[lightgbm_path, ets_path],
        confirm_frozen=True,
        source="role_a",
        out_dir=out,
    )

    print("\nFINAL EVALUATION PASSED")


if __name__ == "__main__":
    main()

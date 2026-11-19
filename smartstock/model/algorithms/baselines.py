"""Baseline: nhu cầu ngày gần nhất; nhu cầu cùng ngày tuần trước."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.data_access import (  # noqa: F401  (re-export)
    FEATURE_REQUIRED_COLUMNS,
    KEY_COLUMNS,
    PROCESSED_DIR,
    SMARTSTOCK_DIR,
    TRAIN_FILE,
    VAL_FEATURE_FILE,
    VAL_FILE,
)
from smartstock.model.algorithms.evaluation import (  # noqa: F401  (re-export)
    build_reference,
    calculate_mae,
    calculate_wape,
    evaluate_long,
    write_benchmark,
)

BASELINE_COLUMNS = ["Last_Value", "Seasonal_Naive"]


def load_role_a_data(
    train_path: str | Path | None = None,
    val_path: str | Path | None = None,
    val_features_path: str | Path | None = None,
    kaggle_train: str | Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Nap (train, val, val_features).

    Neu truyen duong dan file cu the thi dung dung cac file do.
    Neu khong, tu dong dung file Role A; thieu thi dung Kaggle train.csv.
    """
    if train_path or val_path or val_features_path:
        splits = data_access.read_role_a_files(
            train_path or TRAIN_FILE, val_path or VAL_FILE,
            val_features_path or VAL_FEATURE_FILE,
        )
    else:
        splits = data_access.load_splits(include_test=False, kaggle_train=kaggle_train)
    return splits.train, splits.val, splits.val_features


def generate_baseline_predictions(
    train: pd.DataFrame,
    val: pd.DataFrame,
    val_features: pd.DataFrame,
) -> pd.DataFrame:
    """Sinh hai baseline cho dung cac origin/horizon trong val_features.

    Last Value:     sales tai origin_date.
    Seasonal Naive: sales tai forecast_date - 7 ngay.
    Voi horizon 1..7, forecast_date - 7 ngay khong bao gio sau origin_date,
    nen du bao chi dung thong tin co san tai thoi diem du bao.
    """
    for label, frame in [("train", train), ("validation", val)]:
        missing = set(KEY_COLUMNS + ["sales"]) - set(frame.columns)
        if missing:
            raise ValueError(f"{label} thieu cot: {sorted(missing)}")
    missing_features = set(FEATURE_REQUIRED_COLUMNS) - set(val_features.columns)
    if missing_features:
        raise ValueError(f"Validation features thieu cot: {sorted(missing_features)}")
    if val_features.empty:
        raise ValueError("val_features khong co du lieu.")

    history = pd.concat([train, val], ignore_index=True)[["store", "item", "date", "sales"]]
    history["date"] = pd.to_datetime(history["date"]).astype("datetime64[ns]")
    history["sales"] = pd.to_numeric(history["sales"], errors="raise").astype(float)
    if history.duplicated(KEY_COLUMNS).any():
        raise ValueError("Train + Validation co khoa bi trung.")
    if (history["sales"] < 0).any():
        raise ValueError("Du lieu sales khong duoc am.")

    features = val_features.copy()
    features["origin_date"] = pd.to_datetime(features["origin_date"]).astype("datetime64[ns]")
    features["forecast_date"] = pd.to_datetime(features["forecast_date"]).astype("datetime64[ns]")
    features["horizon"] = pd.to_numeric(features["horizon"], errors="raise").astype(int)
    features["target_sales"] = pd.to_numeric(features["target_sales"], errors="raise")

    if not features["horizon"].between(1, 7).all():
        raise ValueError("Horizon phai nam trong 1..7.")
    gap = (features["forecast_date"] - features["origin_date"]).dt.days
    if not gap.eq(features["horizon"]).all():
        raise ValueError("forecast_date phai bang origin_date + horizon ngay.")

    # Nhan thuc te phai khop du lieu goc cua split.
    truth = val[["store", "item", "date", "sales"]].copy()
    truth["date"] = pd.to_datetime(truth["date"]).astype("datetime64[ns]")
    truth = truth.rename(columns={"date": "forecast_date", "sales": "sales_from_val"})
    features = features.merge(
        truth, on=["store", "item", "forecast_date"], how="left", validate="many_to_one"
    )
    if features["sales_from_val"].isna().any():
        raise ValueError("Co forecast_date khong nam trong split tham chieu.")
    if not np.allclose(features["target_sales"], features["sales_from_val"]):
        raise ValueError("target_sales trong feature khong khop du lieu goc.")

    # Hop dong A5: origin_date la ngay cuoi cung duoc phep biet sales.
    features["seasonal_date"] = features["forecast_date"] - pd.Timedelta(days=7)
    if (features["seasonal_date"] > features["origin_date"]).any():
        raise ValueError("Seasonal Naive can du lieu sau origin_date; nguy co leakage.")

    last = history.rename(columns={"date": "origin_date", "sales": "Last_Value"})
    features = features.merge(
        last, on=["store", "item", "origin_date"], how="left", validate="many_to_one"
    )
    if features["Last_Value"].isna().any():
        bad = features.loc[features["Last_Value"].isna()].iloc[0]
        raise ValueError(
            f"Khong co sales tai origin_date={bad['origin_date']}, "
            f"store={bad['store']}, item={bad['item']}."
        )

    seasonal = history.rename(columns={"date": "seasonal_date", "sales": "Seasonal_Naive"})
    features = features.merge(
        seasonal, on=["store", "item", "seasonal_date"], how="left", validate="many_to_one"
    )
    if features["Seasonal_Naive"].isna().any():
        bad = features.loc[features["Seasonal_Naive"].isna()].iloc[0]
        raise ValueError(
            f"Khong co sales tai seasonal_date={bad['seasonal_date']}, "
            f"store={bad['store']}, item={bad['item']}."
        )

    result = features[
        ["store", "item", "origin_date", "forecast_date", "horizon", "target_sales",
         "Last_Value", "Seasonal_Naive"]
    ].rename(columns={"target_sales": "actual_sales"})
    return result.sort_values(
        ["store", "item", "origin_date", "horizon"]
    ).reset_index(drop=True)


def predictions_to_long(predictions: pd.DataFrame) -> pd.DataFrame:
    """Chuyen du bao dang rong sang schema dai de doi chieu voi mo hinh cua C."""
    id_columns = ["store", "item", "origin_date", "forecast_date", "horizon", "actual_sales"]
    long = predictions.melt(
        id_vars=id_columns, value_vars=BASELINE_COLUMNS,
        var_name="model_name", value_name="predicted_sales",
    )
    return long.rename(columns={"item": "item_id"})


def evaluate_predictions(predictions: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Metrics tong the / theo item / theo horizon / theo item+horizon cho 2 baseline."""
    required = {"store", "item", "horizon", "actual_sales", *BASELINE_COLUMNS}
    missing = required - set(predictions.columns)
    if missing:
        raise ValueError(f"Predictions thieu cot: {sorted(missing)}")
    return evaluate_long(predictions_to_long(predictions))


def run_baseline_evaluation(
    kaggle_train: str | Path | None = None,
    out_dir: str | Path | None = None,
    source: str = "auto",
    verbose: bool = True,
) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Chay B end-to-end: nap du lieu -> du bao -> metrics -> ghi file ban giao."""
    splits = data_access.load_splits(
        include_test=False, kaggle_train=kaggle_train, source=source
    )
    predictions = generate_baseline_predictions(splits.train, splits.val, splits.val_features)
    metrics = evaluate_predictions(predictions)
    long = predictions_to_long(predictions)

    out = Path(out_dir) if out_dir else PROCESSED_DIR
    out.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(out / "baseline_predictions_wide.csv", index=False)
    long.to_csv(out / "baseline_predictions_long.csv", index=False)
    names = {
        "overall": "baseline_metrics_overall.csv",
        "by_item": "baseline_metrics_by_item.csv",
        "by_horizon": "baseline_metrics_by_horizon.csv",
        "by_item_horizon": "baseline_metrics_by_item_horizon.csv",
    }
    for key, filename in names.items():
        metrics[key].to_csv(out / filename, index=False)

    # Goi benchmark chung (hop dong, xep hang, phan tich loi, bang bao cao).
    reference = build_reference(splits.val_features)
    write_benchmark(long, reference, out, split="validation", prefix="benchmark_baseline")

    if verbose:
        print("\n=== ROLE B: BASELINE EVALUATION ===")
        print(f"Nguon du lieu: {splits.source}")
        print(f"Validation prediction rows: {len(predictions):,}")
        print("\nOverall metrics:")
        print(metrics["overall"].to_string(index=False))
        print("\nMetrics by horizon:")
        print(metrics["by_horizon"].to_string(index=False))
        print(f"\nKet qua da duoc luu tai: {out}")
    return predictions, metrics


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SmartStock Role B - baseline evaluation")
    parser.add_argument("--kaggle-train", help="Duong dan Kaggle train.csv (neu thieu file Role A)")
    parser.add_argument("--source", choices=["auto", "role_a", "kaggle"], default="auto")
    parser.add_argument("--out-dir", help="Thu muc ghi ket qua (mac dinh: data/processed)")
    parser.add_argument(
        "--verify", action="store_true",
        help="Doi chieu file Role A voi Kaggle train.csv truoc khi chay",
    )
    args = parser.parse_args(argv)

    if args.verify:
        issues = data_access.verify_role_a_against_kaggle(args.kaggle_train)
        if issues:
            print("DOI CHIEU THAT BAI:")
            for issue in issues:
                print(" -", issue)
            return 1
        print("Doi chieu OK: file Role A khop Kaggle train.csv.")

    run_baseline_evaluation(args.kaggle_train, args.out_dir, args.source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

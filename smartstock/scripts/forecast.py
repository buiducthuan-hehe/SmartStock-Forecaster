"""CLI for the C6 seven-day forecast contract consumed by Roles D and E.

Example:
 python -m smartstock.scripts.forecast --source kaggle --kaggle-train PATH

Read the B/A Train+Validation splits; NEVER supply Test data to C6 features.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from smartstock.model.algorithms import data_access
from smartstock.model.forecast_service import OUTPUT_COLUMNS, predict_7days
from smartstock.model.model_registry import DEFAULT_VERSION, load_model_bundle


def run_forecast(
    *,
    kaggle_train: str | Path | None = None,
    source: str = "auto",
    model_dir: str | Path | None = None,
    version: str = DEFAULT_VERSION,
    out_dir: str | Path | None = None,
    store_id: int | None = None,
    item_ids: list[int] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Load saved model and only Train+Validation history, then export for D/E."""
    splits = data_access.load_splits(
        include_test=False, kaggle_train=kaggle_train, source=source,
    )
    history = pd.concat([splits.train, splits.val], ignore_index=True)
    output = predict_7days(
        history, model_dir=model_dir, version=version,
        store_id=store_id, item_ids=item_ids,
    )
    _, metadata = load_model_bundle(model_dir=model_dir, version=version)

    folder = Path(out_dir) if out_dir is not None else data_access.PROCESSED_DIR
    folder.mkdir(parents=True, exist_ok=True)
    csv_path = folder / "role_c_forecast_7d.csv"
    json_path = folder / "role_c_forecast_7d.json"
    output.to_csv(csv_path, index=False, date_format="%Y-%m-%d")
    records = output.copy()
    for column in ("origin_date", "forecast_date"):
        records[column] = records[column].dt.strftime("%Y-%m-%d")
    payload = {
        "schema_version": "1.0",
        "model_name": "LightGBM",
        "model_version": version,
        "trained_through": metadata["trained_through"],
        "origin_date": str(output["origin_date"].iloc[0].date()),
        "horizon_days": 7,
        "n_items": int(output["item_id"].nunique()),
        "n_predictions": len(output),
        "prediction_columns": OUTPUT_COLUMNS,
        "predictions": records.to_dict(orient="records"),
    }
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"C6 PASSED | Model: {version} | Items: {payload['n_items']} | "
        f"Forecasts: {payload['n_predictions']} | Origin: {payload['origin_date']}"
    )
    print(output.head(7).to_string(index=False))
    print(f"CSV for D/E: {csv_path}")
    print(f"JSON for API: {json_path}")
    return output, payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SmartStock Role C6: forecast 7 days")
    parser.add_argument("--source", choices=["auto", "kaggle", "role_a"], default="auto")
    parser.add_argument("--kaggle-train", help="Local Kaggle train.csv (only Train+Val used)")
    parser.add_argument("--model-dir", help="Folder containing trusted saved model bundle")
    parser.add_argument("--version", default=DEFAULT_VERSION)
    parser.add_argument("--out-dir", help="Folder for D/E outputs (default data/processed)")
    parser.add_argument("--store-id", type=int, help="One store, defaults to model scope")
    parser.add_argument("--items", help="Comma-separated item IDs; default all trained items")
    args = parser.parse_args(argv)
    item_ids = None
    if args.items is not None:
        try:
            item_ids = [int(x.strip()) for x in args.items.split(",")]
        except ValueError as exc:
            parser.error(f"--items phai la danh sach so nguyen, vd 1,2,3: {exc}")
    run_forecast(
        kaggle_train=args.kaggle_train, source=args.source,
        model_dir=args.model_dir, version=args.version, out_dir=args.out_dir,
        store_id=args.store_id, item_ids=item_ids,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

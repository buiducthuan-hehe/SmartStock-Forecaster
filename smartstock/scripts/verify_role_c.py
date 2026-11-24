"""C7: verify saved 7-day forecast handoff for Roles D/E/F.

Pure read-only audit. Does not fit a model, load a joblib pickle, or access Test.
Run from the repository root:
    python -m smartstock.scripts.verify_role_c
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from smartstock.model.forecast_service import OUTPUT_COLUMNS
from smartstock.model.model_registry import DEFAULT_VERSION
from smartstock.paths import MODEL_DIR, PROCESSED_DIR

KEYS = ["store", "item_id", "origin_date", "forecast_date", "horizon"]


def _as_records(frame: pd.DataFrame, label: str) -> pd.DataFrame:
    if list(frame.columns) != OUTPUT_COLUMNS:
        raise ValueError(f"{label}: cot phai dung thu tu {OUTPUT_COLUMNS}")
    if frame.empty:
        raise ValueError(f"{label}: tap du bao rong")
    data = frame.copy()
    for col in ("store", "item_id", "horizon"):
        converted = pd.to_numeric(data[col], errors="raise")
        if converted.isna().any() or not np.isfinite(converted.astype(float)).all():
            raise ValueError(f"{label}: {col} co NaN/Inf")
        if not (converted == converted.astype(int)).all():
            raise ValueError(f"{label}: {col} khong phai so nguyen")
        data[col] = converted.astype(int)
    for col in ("origin_date", "forecast_date"):
        # The output contract requires ISO dates, not timestamps.
        as_str = data[col].astype(str)
        parsed = pd.to_datetime(as_str, format="%Y-%m-%d", errors="raise")
        if not parsed.dt.strftime("%Y-%m-%d").eq(as_str).all():
            raise ValueError(f"{label}: {col} phai theo YYYY-MM-DD")
        data[col] = parsed
    data["predicted_sales"] = pd.to_numeric(data["predicted_sales"], errors="raise")
    pred = data["predicted_sales"].to_numpy(dtype=float)
    if not np.isfinite(pred).all() or (pred < 0).any():
        raise ValueError(f"{label}: predicted_sales phai huu han va khong am")
    if not data["model_name"].eq("LightGBM").all():
        raise ValueError(f"{label}: model_name phai la LightGBM")
    if not data["horizon"].between(1, 7).all():
        raise ValueError(f"{label}: horizon phai trong 1..7")
    diff = (data["forecast_date"] - data["origin_date"]).dt.days
    if not diff.eq(data["horizon"]).all():
        raise ValueError(f"{label}: forecast_date phai bang origin_date + horizon")
    if data.duplicated(KEYS).any():
        raise ValueError(f"{label}: trung khoa du bao")
    counts = data.groupby(["store", "item_id"], sort=True)["horizon"].agg(list)
    if not counts.map(lambda seq: sorted(seq) == list(range(1, 8))).all():
        raise ValueError(f"{label}: moi item phai co du horizon 1..7")
    if data["origin_date"].nunique() != 1 or data["store"].nunique() != 1:
        raise ValueError(f"{label}: demo chi duoc co mot origin va mot store")
    return data.sort_values(KEYS).reset_index(drop=True)


def verify_handoff(
    *,
    out_dir: str | Path | None = None,
    model_dir: str | Path | None = None,
    version: str = DEFAULT_VERSION,
) -> dict:
    """Verify model artifact presence, metadata and equivalent CSV/JSON outputs.

    Note: deliberately does not deserialize joblib or read Test sales.
    """
    forecast_dir = Path(out_dir) if out_dir is not None else PROCESSED_DIR
    saved_dir = Path(model_dir) if model_dir is not None else MODEL_DIR
    csv_path = forecast_dir / "role_c_forecast_7d.csv"
    json_path = forecast_dir / "role_c_forecast_7d.json"
    meta_path = saved_dir / f"{version}.json"
    joblib_path = saved_dir / f"{version}.joblib"
    for path in (csv_path, json_path, meta_path, joblib_path):
        if not path.is_file():
            raise FileNotFoundError(f"Thieu file C5/C6: {path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if meta.get("version") != version or meta.get("model_name") != "LightGBM":
        raise ValueError("Metadata C5 sai model/version")
    if meta.get("horizon_days") != 7:
        raise ValueError("Metadata C5 sai horizon_days")
    if (payload.get("schema_version") != "1.0"
            or payload.get("model_name") != "LightGBM"
            or payload.get("model_version") != version
            or payload.get("horizon_days") != 7):
        raise ValueError("JSON C6 sai version/model/schema")
    if payload.get("prediction_columns") != OUTPUT_COLUMNS:
        raise ValueError("JSON C6 sai prediction_columns")
    if payload.get("trained_through") != meta.get("trained_through"):
        raise ValueError("Ngay trained_through giua C5 va C6 khong khop")
    if payload.get("origin_date") != meta.get("trained_through"):
        raise ValueError("Origin C6 khong trung moc train C5")
    if meta.get("test_evaluated") is not False:
        raise ValueError("C5 metadata phai ghi test_evaluated=false truoc Final Test")
    if not isinstance(payload.get("predictions"), list):
        raise ValueError("JSON C6 thieu mang predictions")

    csv_frame = _as_records(pd.read_csv(csv_path), "CSV")
    json_frame = _as_records(pd.DataFrame(payload["predictions"]), "JSON")
    if csv_frame[KEYS + ["model_name"]].equals(json_frame[KEYS + ["model_name"]]) is False:
        raise ValueError("CSV va JSON khac khoa du bao")
    if not np.allclose(csv_frame["predicted_sales"], json_frame["predicted_sales"], rtol=1e-10, atol=1e-9):
        raise ValueError("CSV va JSON khac gia tri predicted_sales")
    if csv_frame["origin_date"].iloc[0].strftime("%Y-%m-%d") != meta["trained_through"]:
        raise ValueError("CSV origin_date khong trung moc train C5")
    items = csv_frame["item_id"].unique().tolist()
    scope_items = set(int(x) for x in meta.get("items", []))
    scope_stores = set(int(x) for x in meta.get("stores", []))
    if not set(items).issubset(scope_items) or not set(csv_frame["store"]).issubset(scope_stores):
        raise ValueError("Forecast nam ngoai scope model C5")
    if payload.get("n_predictions") != len(csv_frame) or payload.get("n_items") != len(items):
        raise ValueError("JSON khai bao sai so du bao/item")
    if not isinstance(meta.get("features"), list) or not meta["features"]:
        raise ValueError("Metadata C5 thieu danh sach features")

    result = {
        "model_version": version,
        "origin_date": meta["trained_through"],
        "n_items": len(items),
        "n_predictions": len(csv_frame),
        "horizon_days": 7,
        "out_dir": str(forecast_dir),
        "model_dir": str(saved_dir),
    }
    print(f"C7 PASSED | Model: {version} | Items: {len(items)} | Forecasts: {len(csv_frame)} | Origin: {meta['trained_through']}")
    print("CSV/JSON contract: OK | No Test data read")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SmartStock C7 - validate Role C handoff")
    parser.add_argument("--out-dir", help="Directory with role_c_forecast_7d.csv/.json")
    parser.add_argument("--model-dir", help="Directory with locally saved model bundle")
    parser.add_argument("--version", default=DEFAULT_VERSION)
    args = parser.parse_args(argv)
    verify_handoff(out_dir=args.out_dir, model_dir=args.model_dir, version=args.version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

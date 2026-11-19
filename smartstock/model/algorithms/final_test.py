from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.baselines import (
    generate_baseline_predictions,
    predictions_to_long,
)
from smartstock.model.algorithms.evaluation import (
    KEY_LONG,
    align_to_reference,
    build_reference,
    make_rolling_origin_frame,
    standardize_prediction_long,
    write_benchmark,
)

LOCK_NAME = "final_test_lock.json"
KEYS_NAME = "test_keys_7d.csv"

def build_test_features(splits: data_access.Splits) -> pd.DataFrame:
    """Khung rolling-origin cho Test: origin dau = ngay cuoi Validation, horizon 1..7."""
    if splits.test is None:
        raise ValueError("Splits khong co Test.")
    history = pd.concat([splits.train, splits.val, splits.test], ignore_index=True)
    return make_rolling_origin_frame(
        history, first_origin=data_access.VAL_END, last_date=data_access.TEST_END,
    )

def export_test_keys(
    out_dir: str | Path | None = None,
    kaggle_train: str | Path | None = None,
    source: str = "auto",
) -> Path:
    """Ghi khoa Test (KHONG co actual_sales) de C sinh du bao."""
    splits = data_access.load_splits(include_test=True, kaggle_train=kaggle_train, source=source)
    reference = build_reference(build_test_features(splits))
    out = Path(out_dir) if out_dir else data_access.PROCESSED_DIR
    out.mkdir(parents=True, exist_ok=True)
    path = out / KEYS_NAME
    reference[KEY_LONG].to_csv(path, index=False)
    return path

def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run_final_test(
    prediction_files: list[str | Path],
    model_names: list[str] | None = None,
    confirm_frozen: bool = False,
    force: bool = False,
    out_dir: str | Path | None = None,
    kaggle_train: str | Path | None = None,
    source: str = "auto",
    verbose: bool = True,
) -> pd.DataFrame:
    if not confirm_frozen:
        raise PermissionError(
            "Test cuoi chi chay sau khi chot mo hinh. Them --confirm-frozen de xac nhan "
            "mo hinh/phien ban da khoa va khong tuning theo Test."
        )
    out = Path(out_dir) if out_dir else data_access.PROCESSED_DIR
    out.mkdir(parents=True, exist_ok=True)
    lock_path = out / LOCK_NAME
    previous = None
    if lock_path.is_file():
        previous = json.loads(lock_path.read_text(encoding="utf-8"))
        if not force:
            raise PermissionError(
                f"Test cuoi da chay luc {previous.get('run_at_utc')} ({LOCK_NAME}). "
                "Khong chay lai de tranh tuning theo Test. Neu that su can, dung --force "
                "va ghi ly do trong bao cao."
            )

    splits = data_access.load_splits(include_test=True, kaggle_train=kaggle_train, source=source)
    features = build_test_features(splits)
    reference = build_reference(features)

    train_val = pd.concat([splits.train, splits.val], ignore_index=True)
    baselines = predictions_to_long(
        generate_baseline_predictions(train_val, splits.test, features)
    )
    frames = [standardize_prediction_long(baselines)]
    names = list(model_names or [])
    for index, file in enumerate(prediction_files):
        name = names[index] if index < len(names) else None
        frames.append(standardize_prediction_long(pd.read_csv(file), model_name=name))
    combined = pd.concat(frames, ignore_index=True)
    if combined.duplicated(KEY_LONG + ["model_name"]).any():
        raise ValueError("Trung model_name/khoa giua cac file du bao.")
    long = align_to_reference(combined, reference)

    write_benchmark(long, reference, out, split="test", prefix="final_test")

    lock = {
        "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "forced_rerun": bool(previous is not None),
        "previous_run_at_utc": previous.get("run_at_utc") if previous else None,
        "data_source": splits.source,
        "models": sorted(long["model_name"].unique()),
        "prediction_files": {str(Path(f)): _sha256(Path(f)) for f in prediction_files},
    }
    lock_path.write_text(json.dumps(lock, indent=2, ensure_ascii=False), encoding="utf-8")

    if verbose:
        overall = pd.read_csv(out / "final_test_metrics_overall.csv")
        print("\n=== DANH GIA TEST CUOI (chay mot lan) ===")
        print(overall.to_string(index=False))
        print(f"\nDa ghi final_test_* va {LOCK_NAME} vao: {out}")
    return long

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Danh gia Test cuoi (mot lan)")
    parser.add_argument("--export-keys", action="store_true",
                        help="Xuat khoa Test (khong co sales) cho C")
    parser.add_argument("--predictions", action="append", default=[])
    parser.add_argument("--model-name", action="append", default=[])
    parser.add_argument("--confirm-frozen", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--kaggle-train")
    parser.add_argument("--source", choices=["auto", "role_a", "kaggle"], default="auto")
    parser.add_argument("--out-dir")
    args = parser.parse_args(argv)

    if args.export_keys:
        path = export_test_keys(args.out_dir, args.kaggle_train, args.source)
        print(f"Da ghi khoa Test (khong co sales): {path}")
        return 0
    run_final_test(args.predictions, args.model_name, args.confirm_frozen, args.force,
                   args.out_dir, args.kaggle_train, args.source)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

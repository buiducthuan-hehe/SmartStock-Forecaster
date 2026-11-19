from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.baselines import (
    generate_baseline_predictions,
    predictions_to_long,
)
from smartstock.model.algorithms.evaluation import (
    align_to_reference,
    build_benchmark,
    build_reference,
    KEY_LONG,
    standardize_prediction_long,
    write_benchmark,
)

def compare_models(
    prediction_files: list[str | Path],
    model_names: list[str] | None = None,
    kaggle_train: str | Path | None = None,
    out_dir: str | Path | None = None,
    source: str = "auto",
    verbose: bool = True,
) -> dict[str, pd.DataFrame]:
    splits = data_access.load_splits(
        include_test=False, kaggle_train=kaggle_train, source=source
    )
    reference = build_reference(splits.val_features)

    baselines = predictions_to_long(
        generate_baseline_predictions(splits.train, splits.val, splits.val_features)
    )
    baselines = standardize_prediction_long(baselines)

    frames = [baselines]
    names = list(model_names or [])
    for index, file in enumerate(prediction_files):
        raw = pd.read_csv(file)
        name = names[index] if index < len(names) else None
        frames.append(standardize_prediction_long(raw, model_name=name))

    combined = pd.concat(frames, ignore_index=True)
    if combined.duplicated(KEY_LONG + ["model_name"]).any():
        raise ValueError("Trung model_name/khoa giua cac file du bao.")
    long = align_to_reference(combined, reference)

    out = Path(out_dir) if out_dir else data_access.PROCESSED_DIR
    write_benchmark(long, reference, out, split="validation", prefix="benchmark")
    bench = build_benchmark(long)
    if verbose:
        print("\n=== SO SANH MO HINH (Validation) ===")
        print(bench["overall"].to_string(index=False))
        print("\nWAPE theo horizon:")
        print(bench["wape_by_horizon"].round(2).to_string(index=False))
        print("\nMo hinh tot nhat theo item (WAPE):")
        print(bench["best_by_item"].round(2).to_string(index=False))
        print(f"\nDa ghi benchmark_* vao: {out}")
    return bench

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="So sanh mo hinh voi baseline (Validation)")
    parser.add_argument("--predictions", action="append", default=[],
                        help="File du bao dang long cua mo hinh (co the lap lai)")
    parser.add_argument("--model-name", action="append", default=[],
                        help="Ten mo hinh neu file thieu cot model_name (theo thu tu file)")
    parser.add_argument("--kaggle-train")
    parser.add_argument("--source", choices=["auto", "role_a", "kaggle"], default="auto")
    parser.add_argument("--out-dir")
    args = parser.parse_args(argv)
    compare_models(args.predictions, args.model_name, args.kaggle_train,
                   args.out_dir, args.source)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

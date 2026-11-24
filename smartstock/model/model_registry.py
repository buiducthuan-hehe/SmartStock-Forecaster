"""Role C5: save/load the selected forecast model and its provenance.

This module never reads Test. Load joblib only from trusted local artifacts.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor

from smartstock.model.algorithms.evaluation import build_reference, reference_fingerprint
from smartstock.model.features import MODEL_FEATURES
from smartstock.paths import MODEL_DIR

REQUIRED_MODELS = {"LightGBM", "ETS", "Seasonal_Naive", "Last_Value"}
DEFAULT_VERSION = "lightgbm_v1"


def get_validation_selection(benchmark_dir: str | Path, val_features: pd.DataFrame) -> dict:
    """Validate B's comparable Validation benchmark, select lowest WAPE."""
    folder = Path(benchmark_dir)
    metrics_path = folder / "benchmark_metrics_overall.csv"
    contract_path = folder / "benchmark_contract.json"
    if not metrics_path.is_file() or not contract_path.is_file():
        raise FileNotFoundError(
            "Thieu benchmark_metrics_overall.csv hoac benchmark_contract.json. "
            "Chay compare_models cho LightGBM va ETS truoc C5."
        )
    overall = pd.read_csv(metrics_path)
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    reference = build_reference(val_features)
    fingerprint = reference_fingerprint(reference)
    if contract.get("split") != "validation" or contract.get("keys_sha256") != fingerprint:
        raise ValueError("Benchmark khong trung Validation/horizon hien tai (fingerprint khac)")
    if int(contract.get("n_rows", -1)) != len(reference):
        raise ValueError("Benchmark khac so dong Validation")
    required_cols = {"model_name", "MAE", "WAPE", "n_samples"}
    if not required_cols.issubset(overall.columns):
        raise ValueError(f"Benchmark thieu cot: {sorted(required_cols - set(overall.columns))}")
    if overall["model_name"].duplicated().any():
        raise ValueError("Benchmark co model_name trung")
    if not REQUIRED_MODELS.issubset(set(overall["model_name"])):
        raise ValueError("Benchmark phai co du 4 mo hinh: LightGBM, ETS va 2 baseline")
    if not REQUIRED_MODELS.issubset(set(contract.get("models", []))):
        raise ValueError("Benchmark contract thieu mo hinh")
    candidates = overall.loc[overall["model_name"].isin(REQUIRED_MODELS)].copy()
    for col in ("MAE", "WAPE", "n_samples"):
        candidates[col] = pd.to_numeric(candidates[col], errors="raise")
    if not np.isfinite(candidates[["MAE", "WAPE"]].to_numpy(float)).all():
        raise ValueError("Benchmark co metrics NaN/Inf")
    if not (candidates["n_samples"].astype(int) == len(reference)).all():
        raise ValueError("Model trong benchmark khong cung tap mau")
    champion = candidates.sort_values(["WAPE", "MAE", "model_name"]).iloc[0]
    if champion["model_name"] != "LightGBM":
        raise ValueError(
            f"LightGBM khong dung dau theo Validation WAPE; "
            f"model hien tai tot nhat: {champion['model_name']}. Dung de xem lai lua chon."
        )
    return {
        "model_name": "LightGBM",
        "validation_mae": float(champion["MAE"]),
        "validation_wape": float(champion["WAPE"]),
        "validation_n_samples": int(champion["n_samples"]),
        "validation_reference_sha256": fingerprint,
        "comparison": [
            {"model_name": str(r.model_name), "MAE": float(r.MAE), "WAPE": float(r.WAPE)}
            for r in candidates.sort_values(["WAPE", "MAE"]).itertuples(index=False)
        ],
    }


def _artifact_paths(model_dir: str | Path | None, version: str) -> tuple[Path, Path]:
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_.-]{0,79}", version) or ".." in version:
        raise ValueError("version khong hop le")
    folder = Path(model_dir) if model_dir is not None else MODEL_DIR
    return folder / f"{version}.joblib", folder / f"{version}.json"


def save_model_bundle(
    model: LGBMRegressor, metadata: dict,
    model_dir: str | Path | None = None,
) -> tuple[Path, Path]:
    """Save model plus JSON; use versioned filenames, no Git commit of binaries."""
    if not isinstance(model, LGBMRegressor) or not hasattr(model, "n_features_in_"):
        raise ValueError("Chi duoc luu LGBMRegressor da fit")
    if list(model.feature_name_) != MODEL_FEATURES:
        raise ValueError("Feature schema cua model khong khop smartstock.model.features")
    version = str(metadata.get("version", DEFAULT_VERSION))
    if metadata.get("model_name") != "LightGBM" or metadata.get("features") != MODEL_FEATURES:
        raise ValueError("Metadata phai ghi dung model_name va features")
    model_path, metadata_path = _artifact_paths(model_dir, version)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    # Files in saved_models should remain local; a user should not git add them.
    temp_model = model_path.with_name(model_path.name + ".tmp")
    temp_metadata = metadata_path.with_name(metadata_path.name + ".tmp")
    try:
        joblib.dump(model, temp_model, compress=3)
        temp_metadata.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temp_model.replace(model_path)
        temp_metadata.replace(metadata_path)
    finally:
        temp_model.unlink(missing_ok=True)
        temp_metadata.unlink(missing_ok=True)
    return model_path, metadata_path


def load_model_bundle(
    model_dir: str | Path | None = None,
    version: str = DEFAULT_VERSION,
) -> tuple[LGBMRegressor, dict]:
    """Reload the trusted, locally created joblib and verify feature contract."""
    model_path, metadata_path = _artifact_paths(model_dir, version)
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if (metadata.get("model_name") != "LightGBM"
            or metadata.get("version") != version
            or metadata.get("features") != MODEL_FEATURES):
        raise ValueError("Model artifact metadata sai version/features")
    model = joblib.load(model_path)  # NEVER load joblib from untrusted sources.
    if not isinstance(model, LGBMRegressor) or list(model.feature_name_) != MODEL_FEATURES:
        raise ValueError("Model artifact khong khop schema features")
    return model, metadata

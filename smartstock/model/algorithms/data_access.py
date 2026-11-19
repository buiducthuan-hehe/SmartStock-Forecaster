from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from smartstock.model.algorithms.evaluation import (
    make_rolling_origin_frame,
    reference_fingerprint,
    build_reference,
)

SMARTSTOCK_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = SMARTSTOCK_DIR.parent
PROCESSED_DIR = SMARTSTOCK_DIR / "data" / "processed"

TRAIN_FILE = PROCESSED_DIR / "train_2013_2016.csv"
VAL_FILE = PROCESSED_DIR / "val_2017_01_09.csv"
VAL_FEATURE_FILE = PROCESSED_DIR / "val_features_7d.csv"
TEST_FILE = PROCESSED_DIR / "test_2017_10_12.csv"

SCOPE_STORE = 1
SCOPE_ITEMS = tuple(range(1, 21))

TRAIN_START, TRAIN_END = "2013-01-01", "2016-12-31"
VAL_START, VAL_END = "2017-01-01", "2017-09-30"
TEST_START, TEST_END = "2017-10-01", "2017-12-31"

KEY_COLUMNS = ["store", "item", "date"]
FEATURE_REQUIRED_COLUMNS = [
    "store", "item", "origin_date", "forecast_date", "horizon", "target_sales",
]
ENV_KAGGLE = "SMARTSTOCK_KAGGLE_TRAIN"

@dataclass
class Splits:
    train: pd.DataFrame
    val: pd.DataFrame
    val_features: pd.DataFrame
    test: pd.DataFrame | None
    source: str  
def find_kaggle_train(explicit: str | Path | None = None) -> Path | None:
    """Tim train.csv cua Kaggle. Thu tu: tham so -> bien moi truong -> thu muc quen thuoc."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    if os.environ.get(ENV_KAGGLE):
        candidates.append(Path(os.environ[ENV_KAGGLE]))
    for base in (SMARTSTOCK_DIR / "data" / "raw", SMARTSTOCK_DIR / "data",
                 REPO_ROOT / "data", REPO_ROOT, Path.cwd()):
        candidates.append(base / "train.csv")
    raw_dir = SMARTSTOCK_DIR / "data" / "raw"
    if raw_dir.is_dir():
        candidates.extend(sorted(raw_dir.glob("*train*.csv")))

    for path in candidates:
        if path.is_file():
            return path
    return None

def read_kaggle_train(path: str | Path) -> pd.DataFrame:
    """Doc train.csv (date, store, item, sales) va kiem tra dinh dang."""
    path = Path(path)
    frame = pd.read_csv(path)
    columns = set(frame.columns)
    if "sales" not in columns and {"id", "date", "store", "item"} <= columns:
        raise ValueError(
            f"{path.name} giong file test.csv cua Kaggle: khong co cot 'sales' nen "
            "khong tinh duoc MAE/WAPE. Hay dung train.csv (date,store,item,sales)."
        )
    missing = {"date", "store", "item", "sales"} - columns
    if missing:
        raise ValueError(f"{path.name} thieu cot: {sorted(missing)}")
    frame = frame[["date", "store", "item", "sales"]].copy()
    frame["date"] = pd.to_datetime(frame["date"])
    frame["sales"] = pd.to_numeric(frame["sales"], errors="raise")
    return frame

def build_splits_from_kaggle(path: str | Path, include_test: bool = False) -> Splits:
    """Tai tao dung cac split cua Role A tu Kaggle train.csv."""
    raw = read_kaggle_train(path)
    raw = raw[(raw["store"] == SCOPE_STORE) & (raw["item"].isin(SCOPE_ITEMS))]
    raw = raw.sort_values(["store", "item", "date"]).reset_index(drop=True)

    expected_days = pd.date_range(TRAIN_START, TEST_END, freq="D")
    for item, group in raw.groupby("item"):
        if len(group) != len(expected_days) or not (
            group["date"].to_numpy("datetime64[ns]")
            == expected_days.to_numpy("datetime64[ns]")
        ).all():
            raise ValueError(
                f"Item {item} khong du ngay lien tuc {TRAIN_START}..{TEST_END} "
                "trong train.csv (thieu hoac trung ngay)."
            )
    if raw["item"].nunique() != len(SCOPE_ITEMS):
        raise ValueError("train.csv khong du item 1..20 cho store 1.")
    if raw["sales"].isna().any() or (raw["sales"] < 0).any():
        raise ValueError("sales trong train.csv bi thieu hoac am.")

    def cut(start: str, end: str) -> pd.DataFrame:
        mask = raw["date"].between(start, end)
        return raw.loc[mask].reset_index(drop=True)

    train, val, test = (
        cut(TRAIN_START, TRAIN_END), cut(VAL_START, VAL_END), cut(TEST_START, TEST_END),
    )
    val_features = make_rolling_origin_frame(
        pd.concat([train, val]), first_origin=TRAIN_END, last_date=VAL_END,
    )
    return Splits(train, val, val_features, test if include_test else None,
                  source=f"kaggle:{Path(path)}")

# Role A 
def _validate_split_frame(label: str, frame: pd.DataFrame) -> None:
    missing = set(KEY_COLUMNS + ["sales"]) - set(frame.columns)
    if missing:
        raise ValueError(f"{label} thieu cot: {sorted(missing)}")
    if frame[KEY_COLUMNS].isna().any().any() or frame["sales"].isna().any():
        raise ValueError(f"{label} co gia tri thieu.")
    if frame.duplicated(KEY_COLUMNS).any():
        raise ValueError(f"{label} co khoa (store,item,date) bi trung.")

def read_role_a_files(
    train_path=TRAIN_FILE, val_path=VAL_FILE, val_features_path=VAL_FEATURE_FILE,
    test_path: str | Path | None = None,
) -> Splits:
    paths = [Path(train_path), Path(val_path), Path(val_features_path)]
    if test_path is not None:
        paths.append(Path(test_path))
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(
                f"Khong tim thay file Role A: {path}\n"
                "Hay chay pipeline A1-A6 truoc khi chay Role B."
            )
    train = pd.read_csv(paths[0], parse_dates=["date"])
    val = pd.read_csv(paths[1], parse_dates=["date"])
    val_features = pd.read_csv(paths[2], parse_dates=["origin_date", "forecast_date"])
    test = pd.read_csv(paths[3], parse_dates=["date"]) if test_path is not None else None

    for label, frame in [("train", train), ("validation", val)] + (
        [("test", test)] if test is not None else []
    ):
        _validate_split_frame(label, frame)
    missing = set(FEATURE_REQUIRED_COLUMNS) - set(val_features.columns)
    if missing:
        raise ValueError(f"val_features_7d.csv thieu cot: {sorted(missing)}")
    return Splits(train, val, val_features, test, source="role_a")

def load_splits(
    include_test: bool = False,
    kaggle_train: str | Path | None = None,
    source: str = "auto",
) -> Splits:
  
    if source not in {"auto", "role_a", "kaggle"}:
        raise ValueError("source phai la auto, role_a hoac kaggle.")

    role_a_ready = all(p.is_file() for p in (TRAIN_FILE, VAL_FILE, VAL_FEATURE_FILE)) and (
        TEST_FILE.is_file() or not include_test
    )
    if source in {"auto", "role_a"} and role_a_ready:
        return read_role_a_files(test_path=TEST_FILE if include_test else None)
    if source == "role_a":
        raise FileNotFoundError(
            "Thieu file Role A trong smartstock/data/processed/. "
            "Chay pipeline A hoac dung --source kaggle."
        )

    kaggle_path = find_kaggle_train(kaggle_train)
    if kaggle_path is None:
        raise FileNotFoundError(
            "Khong co file Role A va cung khong tim thay train.csv cua Kaggle.\n"
            "Cach xu ly: dat train.csv vao smartstock/data/raw/train.csv, hoac chay\n"
            "  python -m smartstock.model.algorithms.baselines --kaggle-train <duong_dan>\n"
            f"hoac dat bien moi truong {ENV_KAGGLE}."
        )
    return build_splits_from_kaggle(kaggle_path, include_test=include_test)

def verify_role_a_against_kaggle(kaggle_train: str | Path | None = None) -> list[str]:
    """Doi chieu file Role A voi Kaggle train.csv. Tra ve danh sach van de (rong = khop)."""
    kaggle_path = find_kaggle_train(kaggle_train)
    if kaggle_path is None:
        return ["Khong tim thay Kaggle train.csv de doi chieu."]
    role_a = read_role_a_files(test_path=TEST_FILE if TEST_FILE.is_file() else None)
    kaggle = build_splits_from_kaggle(kaggle_path, include_test=role_a.test is not None)

    issues: list[str] = []
    pairs = [("train", role_a.train, kaggle.train), ("validation", role_a.val, kaggle.val)]
    if role_a.test is not None:
        pairs.append(("test", role_a.test, kaggle.test))
    for label, a_frame, k_frame in pairs:
        a_sorted = a_frame[["store", "item", "date", "sales"]].sort_values(
            ["store", "item", "date"]).reset_index(drop=True)
        k_sorted = k_frame[["store", "item", "date", "sales"]].sort_values(
            ["store", "item", "date"]).reset_index(drop=True)
        if len(a_sorted) != len(k_sorted):
            issues.append(f"{label}: Role A {len(a_sorted)} dong, Kaggle {len(k_sorted)} dong.")
        elif not (a_sorted[["store", "item", "date"]].equals(k_sorted[["store", "item", "date"]])
                  and (a_sorted["sales"].to_numpy(float) == k_sorted["sales"].to_numpy(float)).all()):
            issues.append(f"{label}: gia tri/khoa khac Kaggle train.csv.")

    fp_a = reference_fingerprint(build_reference(role_a.val_features))
    fp_k = reference_fingerprint(build_reference(kaggle.val_features))
    if fp_a != fp_k:
        issues.append("val_features_7d.csv khac bo origin/horizon sinh tu Kaggle.")
    return issues

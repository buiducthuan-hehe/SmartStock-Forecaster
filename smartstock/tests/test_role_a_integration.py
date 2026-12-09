"""A6 — Kiểm thử tích hợp dùng dữ liệu GIẢ LẬP; không cần Kaggle CSV."""

from __future__ import annotations

import shutil

import pandas as pd
import pytest

from smartstock.data.scripts.verify_role_a import (
    run_role_a_pipeline, verify_outputs, sha256_file,
)


@pytest.fixture(scope="module")
def sample_run(tmp_path_factory):
    root = tmp_path_factory.mktemp("role_a6")
    raw = root / "train.csv"
    days = pd.date_range("2013-01-01", "2017-12-31")
    pd.DataFrame({
        "date": days,
        "store": 1,
        "item": 1,
        "sales": [(i % 7) * 2 + 10 for i in range(len(days))],
    }).to_csv(raw, index=False)
    out = root / "processed"
    report = run_role_a_pipeline(raw, out, store_id=1, item_ids=(1,))
    return raw, out, report


def test_a1_to_a6_counts(sample_run):
    _, _, report = sample_run
    assert report["status"] == "PASSED"
    assert report["counts"] == {
        "selected": 1826,
        "train": 1461,
        "val": 273,
        "test": 92,
        "train_features": (1461 - 28 - 7 + 1) * 7,
        "val_features": (273 - 7 + 1) * 7,
    }


def test_a6_manifest_and_hashes(sample_run):
    _, out, report = sample_run
    again = verify_outputs(out, store_id=1, item_ids=(1,))
    assert again["file_sha256"] == report["file_sha256"]
    assert (out / "role_a_verification.json").exists()


def test_no_features_created_from_test(sample_run):
    _, out, report = sample_run
    assert report["test_features_generated"] is False
    assert not (out / "test_features_7d.csv").exists()
    val = pd.read_csv(out / "val_features_7d.csv")
    assert val["forecast_date"].max() == "2017-09-30"
    assert val["origin_date"].min() == "2016-12-31"
    assert val["horizon"].between(1, 7).all()


def test_future_label_does_not_enter_features(sample_run):
    _, out, _ = sample_run
    val = pd.read_csv(out / "val_features_7d.csv")
    first = val[val["origin_date"] == "2016-12-31"].sort_values("horizon")
    assert first["horizon"].tolist() == list(range(1, 8))
    assert first["lag_1"].nunique() == 1
    assert first["rolling_mean_7"].nunique() == 1
    assert "target_sales" in first.columns  # chỉ là nhãn đầu ra


def test_sha256_detects_modified_csv(sample_run, tmp_path):
    _, out, _ = sample_run
    # Không động vào dữ liệu fixture được các test khác sử dụng.
    replica = tmp_path / "output"
    shutil.copytree(out, replica)
    changed = replica / "val_2017_01_09.csv"
    original_sha = sha256_file(changed)
    with changed.open("a", encoding="utf-8") as f:
        f.write("2017-01-01,1,1,99999\n")
    assert sha256_file(changed) != original_sha
    with pytest.raises(ValueError, match="SHA256"):
        verify_outputs(replica, store_id=1, item_ids=(1,))


def test_repeated_run_is_identical(sample_run, tmp_path):
    raw, _, report = sample_run
    second = run_role_a_pipeline(raw, tmp_path / "second", store_id=1, item_ids=(1,))
    assert report["file_sha256"] == second["file_sha256"]


def test_bad_raw_data_is_rejected(sample_run, tmp_path):
    raw, _, _ = sample_run
    data = pd.read_csv(raw)
    data.loc[0, "sales"] = -10
    bad = tmp_path / "bad.csv"
    data.to_csv(bad, index=False)
    with pytest.raises(ValueError, match="Dữ liệu không đạt"):
        run_role_a_pipeline(bad, tmp_path / "invalid", store_id=1, item_ids=(1,))

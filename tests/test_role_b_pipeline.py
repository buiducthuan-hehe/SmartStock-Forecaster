import json

import numpy as np
import pandas as pd
import pytest

from smartstock.model.algorithms import data_access
from smartstock.model.algorithms.baselines import (
    generate_baseline_predictions,
    predictions_to_long,
    run_baseline_evaluation,
)
from smartstock.model.algorithms.compare_models import compare_models
from smartstock.model.algorithms.evaluation import (
    KEY_LONG,
    align_to_reference,
    build_benchmark,
    build_contract,
    build_reference,
    calculate_bias,
    error_analysis,
    make_rolling_origin_frame,
    reference_fingerprint,
    standardize_prediction_long,
)
from smartstock.model.algorithms.final_test import (
    LOCK_NAME,
    export_test_keys,
    run_final_test,
)

def make_kaggle_frame(stores=(1, 2), items=range(1, 25)) -> pd.DataFrame:
    """Gia lap train.csv cua Kaggle: co chu ky tuan + xu huong nhe."""
    dates = pd.date_range("2013-01-01", "2017-12-31", freq="D")
    rng = np.random.default_rng(0)
    rows = []
    for store in stores:
        for item in items:
            base = 10 + item + store
            weekly = np.array([0, -2, -1, 0, 1, 4, 5])[dates.dayofweek]
            trend = np.linspace(0, 5, len(dates))
            sales = np.maximum(0, np.round(base + weekly + trend + rng.normal(0, 2, len(dates))))
            rows.append(pd.DataFrame({
                "date": dates.strftime("%Y-%m-%d"), "store": store, "item": item,
                "sales": sales.astype(int),
            }))
    return pd.concat(rows, ignore_index=True)

@pytest.fixture(scope="module")
def kaggle_csv(tmp_path_factory):
    path = tmp_path_factory.mktemp("kaggle") / "train.csv"
    make_kaggle_frame().to_csv(path, index=False)
    return path

#  bộ nạp
def test_kaggle_splits_match_role_a_contract(kaggle_csv):
    splits = data_access.build_splits_from_kaggle(kaggle_csv, include_test=True)
    assert len(splits.train) == 29_220
    assert len(splits.val) == 5_460
    assert len(splits.test) == 1_840
    assert len(splits.val_features) == 37_380
    assert set(splits.train["store"]) == {1}
    assert set(splits.train["item"]) == set(range(1, 21))
    assert splits.train["date"].max() == pd.Timestamp("2016-12-31")
    assert splits.val["date"].min() == pd.Timestamp("2017-01-01")
    assert splits.val["date"].max() == pd.Timestamp("2017-09-30")

def test_kaggle_loader_excludes_test_by_default(kaggle_csv):
    splits = data_access.build_splits_from_kaggle(kaggle_csv)
    assert splits.test is None

def test_kaggle_test_csv_without_sales_is_rejected(tmp_path):
    path = tmp_path / "test.csv"
    pd.DataFrame({"id": [0, 1], "date": ["2018-01-01"] * 2, "store": 1, "item": [1, 2]}).to_csv(
        path, index=False
    )
    with pytest.raises(ValueError, match="khong co cot 'sales'"):
        data_access.read_kaggle_train(path)

def test_kaggle_missing_days_rejected(tmp_path):
    frame = make_kaggle_frame(stores=(1,), items=range(1, 21))
    frame = frame.drop(frame.index[100])
    path = tmp_path / "train.csv"
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="khong du ngay"):
        data_access.build_splits_from_kaggle(path)

# điểm khởi đầu trượt
def test_rolling_origin_shape_and_contract():
    dates = pd.date_range("2016-12-20", periods=30, freq="D")
    history = pd.DataFrame({"date": dates, "store": 1, "item": 1, "sales": np.arange(30.0)})
    frame = make_rolling_origin_frame(history, "2016-12-31", dates[-1])
    # origin tu 12-31 den (cuoi - 7 ngay = 01-11) => 12 origin x 7 horizon
    assert frame["origin_date"].nunique() == 12
    assert len(frame) == 12 * 7
    gap = (frame["forecast_date"] - frame["origin_date"]).dt.days
    assert gap.eq(frame["horizon"]).all()
    assert frame["forecast_date"].max() == dates[-1]
    assert frame["horizon"].between(1, 7).all()

def test_rolling_origin_too_short_raises():
    dates = pd.date_range("2016-12-25", periods=5, freq="D")
    history = pd.DataFrame({"date": dates, "store": 1, "item": 1, "sales": 1.0})
    with pytest.raises(ValueError):
        make_rolling_origin_frame(history, "2016-12-27", dates[-1])

#  đầu cuối B
def test_baseline_end_to_end_from_kaggle(kaggle_csv, tmp_path):
    predictions, metrics = run_baseline_evaluation(
        kaggle_train=kaggle_csv, out_dir=tmp_path, source="kaggle", verbose=False
    )
    assert len(predictions) == 37_380
    for name in [
        "baseline_predictions_long.csv", "baseline_metrics_overall.csv",
        "baseline_metrics_by_item.csv", "baseline_metrics_by_horizon.csv",
        "baseline_metrics_by_item_horizon.csv", "benchmark_baseline_contract.json",
        "benchmark_baseline_report_table.md", "benchmark_baseline_errors_by_day_of_week.csv",
    ]:
        assert (tmp_path / name).is_file(), name
    assert set(metrics["overall"]["model_name"]) == {"Last_Value", "Seasonal_Naive"}
    assert len(metrics["by_item_horizon"]) == 20 * 7 * 2
    contract = json.loads((tmp_path / "benchmark_baseline_contract.json").read_text())
    assert contract["n_rows"] == 37_380 and contract["n_origins"] == 267

def test_baseline_values_follow_definition(kaggle_csv):
    splits = data_access.build_splits_from_kaggle(kaggle_csv)
    preds = generate_baseline_predictions(splits.train, splits.val, splits.val_features)
    full = pd.concat([splits.train, splits.val]).set_index(["store", "item", "date"])["sales"]
    row = preds.iloc[123]
    assert row["Last_Value"] == full[(row["store"], row["item"], row["origin_date"])]
    assert row["Seasonal_Naive"] == full[
        (row["store"], row["item"], row["forecast_date"] - pd.Timedelta(days=7))
    ]

#  sự liên kết / hợp đồng 
def _small_reference():
    dates = pd.date_range("2017-01-01", periods=14, freq="D")
    history = pd.DataFrame({"date": dates, "store": 1, "item": 1, "sales": np.arange(14.0) + 5})
    return build_reference(make_rolling_origin_frame(history, "2017-01-01", dates[-1]))

def _model_long(reference, name, offset):
    frame = reference.copy()
    frame["model_name"] = name
    frame["predicted_sales"] = frame["actual_sales"] + offset
    return frame.drop(columns=["actual_sales"])

def test_align_accepts_exact_key_set_and_attaches_actuals():
    ref = _small_reference()
    long = align_to_reference(standardize_prediction_long(_model_long(ref, "M", 1.0)), ref)
    assert len(long) == len(ref)
    assert np.allclose(long["predicted_sales"] - long["actual_sales"], 1.0)

def test_align_rejects_missing_keys():
    ref = _small_reference()
    pred = standardize_prediction_long(_model_long(ref, "M", 0.0).iloc[:-3])
    with pytest.raises(ValueError, match="khong khop tap mau"):
        align_to_reference(pred, ref)

def test_align_rejects_extra_keys():
    ref = _small_reference()
    extra = _model_long(ref, "M", 0.0)
    extra = pd.concat([extra, extra.iloc[[0]].assign(
        origin_date=extra["origin_date"].iloc[0] - pd.Timedelta(days=30),
        forecast_date=extra["forecast_date"].iloc[0] - pd.Timedelta(days=30),
    )])
    with pytest.raises(ValueError, match="khong khop tap mau"):
        align_to_reference(standardize_prediction_long(extra), ref)

def test_align_rejects_wrong_actuals():
    ref = _small_reference()
    pred = _model_long(ref, "M", 0.0)
    pred["actual_sales"] = ref["actual_sales"] + 100
    with pytest.raises(ValueError, match="khong khop Validation"):
        align_to_reference(standardize_prediction_long(pred), ref)

def test_standardize_renames_item_and_requires_model_name():
    ref = _small_reference()
    pred = _model_long(ref, "M", 0.0).rename(columns={"item_id": "item"}).drop(columns="model_name")
    with pytest.raises(ValueError, match="model_name"):
        standardize_prediction_long(pred)
    ok = standardize_prediction_long(pred, model_name="LGBM")
    assert "item_id" in ok.columns and set(ok["model_name"]) == {"LGBM"}

def test_standardize_rejects_bad_horizon_gap_and_nan():
    ref = _small_reference()
    bad_gap = _model_long(ref, "M", 0.0)
    bad_gap["horizon"] = (bad_gap["horizon"] % 7) + 1
    with pytest.raises(ValueError):
        standardize_prediction_long(bad_gap)
    nan_pred = _model_long(ref, "M", 0.0)
    nan_pred.loc[nan_pred.index[0], "predicted_sales"] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        standardize_prediction_long(nan_pred)

def test_fingerprint_is_stable_and_sensitive():
    ref = _small_reference()
    assert reference_fingerprint(ref) == reference_fingerprint(ref.sample(frac=1, random_state=1))
    assert reference_fingerprint(ref) != reference_fingerprint(ref.iloc[:-1])
    contract = build_contract(ref, "validation", ["B", "A"])
    assert contract["models"] == ["A", "B"] and contract["n_rows"] == len(ref)

# điểm chuẩn / lỗi
def test_benchmark_ranks_and_best_by_item():
    ref = _small_reference()
    long = align_to_reference(standardize_prediction_long(pd.concat([
        _model_long(ref, "good", 0.5), _model_long(ref, "bad", 3.0),
    ])), ref)
    bench = build_benchmark(long)
    overall = bench["overall"].set_index("model_name")
    assert overall.loc["good", "rank_WAPE"] == 1 and overall.loc["bad", "rank_WAPE"] == 2
    assert overall.loc["good", "MAE"] == pytest.approx(0.5)
    assert set(bench["best_by_item"]["best_model"]) == {"good"}
    assert set(bench["wape_by_horizon"].columns) == {"horizon", "good", "bad"}

def test_error_analysis_bias_sign_and_groups():
    ref = _small_reference()
    over = align_to_reference(standardize_prediction_long(_model_long(ref, "over", 2.0)), ref)
    errors = error_analysis(over)
    assert set(errors) == {
        "by_day_of_week", "by_month", "by_item_bias", "by_horizon_bias", "worst_item_horizon",
    }
    assert (errors["by_item_bias"]["bias"] > 0).all()
    assert calculate_bias([1, 2], [2, 3]) == pytest.approx(1.0)
    assert set(errors["by_day_of_week"]["day_of_week"].astype(str)) <= {
        "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"
    }


def test_compare_models_with_external_model(kaggle_csv, tmp_path):
    splits = data_access.build_splits_from_kaggle(kaggle_csv)
    ref = build_reference(splits.val_features)
    c_pred = ref.copy()
    c_pred["model_name"] = "C_dummy"
    c_pred["predicted_sales"] = c_pred["actual_sales"] * 1.02
    c_file = tmp_path / "c.csv"
    c_pred.drop(columns="actual_sales").to_csv(c_file, index=False)

    bench = compare_models([c_file], kaggle_train=kaggle_csv, out_dir=tmp_path,
                           source="kaggle", verbose=False)
    overall = bench["overall"].set_index("model_name")
    assert set(overall.index) == {"Last_Value", "Seasonal_Naive", "C_dummy"}
    assert overall.loc["C_dummy", "rank_WAPE"] == 1
    assert (tmp_path / "benchmark_contract.json").is_file()


def test_compare_models_rejects_incomplete_model(kaggle_csv, tmp_path):
    splits = data_access.build_splits_from_kaggle(kaggle_csv)
    ref = build_reference(splits.val_features)
    c_pred = ref.iloc[:-50].copy()
    c_pred["model_name"] = "C_partial"
    c_pred["predicted_sales"] = c_pred["actual_sales"]
    c_file = tmp_path / "c.csv"
    c_pred.drop(columns="actual_sales").to_csv(c_file, index=False)
    with pytest.raises(ValueError, match="khong khop tap mau"):
        compare_models([c_file], kaggle_train=kaggle_csv, out_dir=tmp_path,
                       source="kaggle", verbose=False)


#  final test
def _prepare_c_test_file(kaggle_csv, tmp_path):
    splits = data_access.build_splits_from_kaggle(kaggle_csv, include_test=True)
    keys_path = export_test_keys(tmp_path, kaggle_csv, "kaggle")
    keys = pd.read_csv(keys_path)
    assert "actual_sales" not in keys.columns  
    assert len(keys) == 86 * 20 * 7  
    c_file = tmp_path / "c_test.csv"
    keys.assign(model_name="C_dummy", predicted_sales=10.0).to_csv(c_file, index=False)
    return c_file, splits

def test_final_test_requires_confirmation(kaggle_csv, tmp_path):
    c_file, _ = _prepare_c_test_file(kaggle_csv, tmp_path)
    with pytest.raises(PermissionError, match="confirm-frozen"):
        run_final_test([c_file], out_dir=tmp_path, kaggle_train=kaggle_csv,
                       source="kaggle", verbose=False)


def test_final_test_runs_once_then_locks(kaggle_csv, tmp_path):
    c_file, _ = _prepare_c_test_file(kaggle_csv, tmp_path)
    long = run_final_test([c_file], confirm_frozen=True, out_dir=tmp_path,
                          kaggle_train=kaggle_csv, source="kaggle", verbose=False)
    assert set(long["model_name"]) == {"Last_Value", "Seasonal_Naive", "C_dummy"}
    assert (tmp_path / LOCK_NAME).is_file()
    assert (tmp_path / "final_test_metrics_overall.csv").is_file()

    with pytest.raises(PermissionError, match="da chay"):
        run_final_test([c_file], confirm_frozen=True, out_dir=tmp_path,
                       kaggle_train=kaggle_csv, source="kaggle", verbose=False)

    run_final_test([c_file], confirm_frozen=True, force=True, out_dir=tmp_path,
                   kaggle_train=kaggle_csv, source="kaggle", verbose=False)
    lock = json.loads((tmp_path / LOCK_NAME).read_text(encoding="utf-8"))
    assert lock["forced_rerun"] is True

def test_baseline_module_never_loads_test(kaggle_csv):
    splits = data_access.load_splits(include_test=False, kaggle_train=kaggle_csv, source="kaggle")
    assert splits.test is None
    assert splits.val_features["forecast_date"].max() <= pd.Timestamp("2017-09-30")


@pytest.mark.skipif(
    not all(p.is_file() for p in (
        data_access.TRAIN_FILE, data_access.VAL_FILE, data_access.VAL_FEATURE_FILE)),
    reason="Chua co file Role A trong smartstock/data/processed/",
)
def test_role_a_files_integration():
    splits = data_access.load_splits(include_test=False, source="role_a")
    preds = generate_baseline_predictions(splits.train, splits.val, splits.val_features)
    assert len(preds) == len(splits.val_features)
    assert predictions_to_long(preds)[KEY_LONG[:1]].notna().all().all()

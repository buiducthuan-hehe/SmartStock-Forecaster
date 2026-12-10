"""A4 — unit/integration tests. Không yêu cầu train.csv Kaggle để chạy."""
import pandas as pd
import pytest

from smartstock.data.scripts.time_split import run_time_split, split_by_time


TOY_PERIODS = {
    "train": ("2017-01-01", "2017-01-10"),
    "val": ("2017-01-11", "2017-01-20"),
    "test": ("2017-01-21", "2017-01-30"),
}


def toy_sales():
    rows = [
        {"date": day, "store": 1, "item": item, "sales": item * 100 + day.day}
        for item in (1, 2)
        for day in pd.date_range("2017-01-01", "2017-01-30", freq="D")
    ]
    return pd.DataFrame(rows).sample(frac=1, random_state=42).reset_index(drop=True)


def test_correct_sizes_and_time_boundaries():
    split = split_by_time(toy_sales(), TOY_PERIODS)
    assert {name: len(x) for name, x in split.items()} == {
        "train": 20, "val": 20, "test": 20
    }
    for name, (start, end) in TOY_PERIODS.items():
        assert split[name]["date"].min() == pd.Timestamp(start)
        assert split[name]["date"].max() == pd.Timestamp(end)


def test_no_date_overlap_and_no_lost_rows():
    split = split_by_time(toy_sales(), TOY_PERIODS)
    sets = {name: set(x["date"].unique()) for name, x in split.items()}
    assert sets["train"].isdisjoint(sets["val"])
    assert sets["train"].isdisjoint(sets["test"])
    assert sets["val"].isdisjoint(sets["test"])
    assert sum(map(len, split.values())) == len(toy_sales())


def test_does_not_mutate_input():
    source = toy_sales()
    before = source.copy(deep=True)
    split_by_time(source, TOY_PERIODS)
    pd.testing.assert_frame_equal(source, before)


@pytest.mark.parametrize("periods", [
    {"train": ("2017-01-01", "2017-01-10"),
     "val": ("2017-01-10", "2017-01-20"),
     "test": ("2017-01-21", "2017-01-30")},  # overlap
    {"train": ("2017-01-01", "2017-01-10"),
     "val": ("2017-01-12", "2017-01-20"),
     "test": ("2017-01-21", "2017-01-30")},  # gap
    {"train": ("2017-01-10", "2017-01-01"),
     "val": ("2017-01-11", "2017-01-20"),
     "test": ("2017-01-21", "2017-01-30")},  # reversed
    {"train": ("2017-01-01", "2017-01-10"),
     "val": ("2017-01-11", "2017-01-20")},  # missing test
    {"train": ("2017-01-01", "2017-01-03"),
     "val": ("2017-01-04", "2017-01-20"),
     "test": ("2017-01-21", "2017-01-30")},  # train too short
])
def test_invalid_periods_rejected(periods):
    with pytest.raises(ValueError):
        split_by_time(toy_sales(), periods)


def test_missing_day_rejected():
    df = toy_sales()
    df = df.loc[~((df["item"] == 1) & (df["date"] == pd.Timestamp("2017-01-15")))]
    with pytest.raises(ValueError, match="missing_days_total"):
        split_by_time(df, TOY_PERIODS)


def test_duplicate_date_key_rejected():
    df = toy_sales()
    df = pd.concat([df, df.head(1)], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate_keys"):
        split_by_time(df, TOY_PERIODS)


def test_out_of_range_data_rejected():
    df = toy_sales()
    df.loc[df.index[0], "date"] = pd.Timestamp("2016-12-31")
    with pytest.raises(ValueError):
        split_by_time(df, TOY_PERIODS)


def test_empty_set_rejected():
    custom = dict(TOY_PERIODS)
    custom["test"] = ("2017-01-21", "2017-02-10")
    with pytest.raises(ValueError):
        split_by_time(toy_sales(), custom)


def test_end_to_end_writes_csv_and_manifest(tmp_path):
    source = tmp_path / "store1_items20.csv"
    output = tmp_path / "processed"
    toy_sales().to_csv(source, index=False, date_format="%Y-%m-%d")
    manifest = run_time_split(
        source, output_dir=output, periods=TOY_PERIODS,
        expected_store=1, expected_items=(1, 2),
    )
    assert manifest["total_rows"] == 60
    assert manifest["splits"]["train"]["rows"] == 20
    assert manifest["splits"]["val"]["rows"] == 20
    assert manifest["splits"]["test"]["rows"] == 20
    assert (output / "train_20170101_20170110.csv").exists()
    assert (output / "val_20170111_20170120.csv").exists()
    assert (output / "test_20170121_20170130.csv").exists()
    assert (output / "time_split_manifest.json").exists()


def test_wrong_store_or_item_rejected(tmp_path):
    source = tmp_path / "selected.csv"
    toy_sales().to_csv(source, index=False, date_format="%Y-%m-%d")
    with pytest.raises(ValueError, match="cửa hàng"):
        run_time_split(source, tmp_path / "out", TOY_PERIODS, expected_store=2, expected_items=(1, 2))
    with pytest.raises(ValueError, match="mặt hàng"):
        run_time_split(source, tmp_path / "out", TOY_PERIODS, expected_store=1, expected_items=(1, 3))

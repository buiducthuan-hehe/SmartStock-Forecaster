from smartstock import config, paths


def test_import_va_duong_dan():
    assert config.HORIZON_DAYS == 7
    assert paths.RAW_TRAIN.name == "train.csv"
    assert "raw_data" in str(paths.RAW_DIR)
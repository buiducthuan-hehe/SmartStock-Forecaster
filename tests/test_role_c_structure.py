"""Kiểm tra thay đổi cấu trúc KHÔNG làm đứt hợp đồng C2/B."""
from __future__ import annotations

import pytest

from smartstock.model import features
from smartstock.model.algorithms import lightgbm_model
from smartstock.scripts import training


def test_public_lightgbm_api_is_preserved():
    assert features.MODEL_FEATURES == lightgbm_model.MODEL_FEATURES
    assert features.make_model_frame is lightgbm_model.make_model_frame
    assert features.make_origin_features is lightgbm_model.make_origin_features
    assert "target_sales" not in lightgbm_model.MODEL_FEATURES
    assert "actual_sales" not in lightgbm_model.MODEL_FEATURES


def test_training_entrypoint_dispatches_lightgbm(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(lightgbm_model, "run_lightgbm", lambda **kwargs: calls.append(kwargs))
    code = training.main(["--model", "lightgbm", "--source", "kaggle",
                          "--kaggle-train", str(tmp_path / "train.csv"),
                          "--out-dir", str(tmp_path), "--n-estimators", "13"])
    assert code == 0
    assert calls == [{"kaggle_train": str(tmp_path / "train.csv"),
                      "source": "kaggle", "out_dir": str(tmp_path),
                      "n_estimators": 13}]


def test_ets_placeholder_has_clear_message(monkeypatch):
    from smartstock.model.algorithms import ets_model
    # Trong test, mo phong C3 chua co de kiem tra loi than thien.
    monkeypatch.delattr(ets_model, "run_ets", raising=False)
    with pytest.raises(SystemExit) as ex:
        training.main(["--model", "ets", "--source", "role_a"])
    assert ex.value.code == 2

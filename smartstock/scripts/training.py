"""Điểm chạy HUẤN LUYỆN chính thức của SmartStock.

Chạy từ thư mục gốc:
  python -m smartstock.scripts.training --model lightgbm --source kaggle --kaggle-train "PATH\train.csv"

C3 ETS sẽ được kích hoạt sau khi ets_model.py có hàm run_ets();
không cần tạo thêm script training riêng.
"""
from __future__ import annotations

import argparse


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SmartStock: huan luyen mo hinh du bao 7 ngay")
    parser.add_argument("--model", choices=["lightgbm", "ets"], default="lightgbm")
    parser.add_argument("--source", choices=["auto", "role_a", "kaggle"], default="auto")
    parser.add_argument("--kaggle-train", help="Duong dan train.csv Kaggle neu source=kaggle")
    parser.add_argument("--out-dir", help="Thu muc ket qua (mac dinh smartstock/data/processed)")
    parser.add_argument("--n-estimators", type=int, default=180,
                        help="So cay LightGBM; khong ap dung cho ETS")
    args = parser.parse_args(argv)

    if args.model == "lightgbm":
        from smartstock.model.algorithms import lightgbm_model
        lightgbm_model.run_lightgbm(
            kaggle_train=args.kaggle_train, source=args.source,
            out_dir=args.out_dir, n_estimators=args.n_estimators,
        )
    else:
        from smartstock.model.algorithms import ets_model
        run_ets = getattr(ets_model, "run_ets", None)
        if not callable(run_ets):
            parser.error("ETS la buoc C3, chua trien khai. Hoan thanh ets_model.py truoc.")
        run_ets(kaggle_train=args.kaggle_train, source=args.source,
                out_dir=args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Tập trung các đường dẫn của dự án. Mọi module dùng file này, không tự ghi đường dẫn."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "smartstock"

# Dữ liệu Kaggle và sản phẩm phái sinh: CHỈ TRÊN MÁY, không đưa lên Git
RAW_DIR = PKG / "data" / "raw_data"
RAW_TRAIN = RAW_DIR / "train.csv"
PROCESSED_DIR = PKG / "data" / "processed"
MODEL_DIR = PKG / "model" / "saved_models"

# Dữ liệu mô phỏng do nhóm tự sinh: được đưa lên Git
SAMPLE_DIR = PKG / "data" / "sample"

# Kết quả tổng hợp nộp cho cô: được đưa lên Git
REPORT_DIR = ROOT / "report" / "eval_result"
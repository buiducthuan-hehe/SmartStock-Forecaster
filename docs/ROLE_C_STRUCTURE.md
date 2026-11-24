# SmartStock – Chuẩn hóa cấu trúc trước khi làm C3 (Role C)

**Trạng thái:** C2 LightGBM đã đạt test và Validation trên máy người C; C3 ETS **chưa tích hợp** trên máy người C. Đây là bản refactor **tối thiểu, có thể kiểm thử**.

## 1. Mục tiêu

- Giữ một package chính: `smartstock/`, không tạo `src/` thứ hai hoặc `role_c/` độc lập.
- Giữ `smartstock/model/algorithms/` dành cho thuật toán của B/C; `smartstock/model/features.py` chỉ xử lý các đặc trưng tại mốc dự báo.
- Giữ module `data_access.py`, `evaluation.py`, `compare_models.py` của B **không thay đổi**.
- Tạo một điểm chạy `smartstock/scripts/training.py` dùng chung C2 và C3. Khi C3 hoàn tất, lựa chọn `--model ets` mới chạy được.
- Kiểm thử ở `tests/` cấp gốc; tài liệu chính thức đặt trong `docs/algorithms/`, tài liệu quy trình ở `docs/`.
- KHÔNG di chuyển, xóa hay đổi tên notebook, dữ liệu hay module A/B/D/E/F.

## 2. Cấu trúc sau khi áp dụng

```text
SmartStock-Forecaster/
├── smartstock/
│   ├── config.py                       # tham số chung; chưa sửa
│   ├── paths.py                        # đường dẫn chung; chưa sửa
│   ├── data/                           # vai trò A, không đụng
│   ├── model/
│   │   ├── features.py                 # [MỚI] tạo X tại origin_date
│   │   ├── algorithms/
│   │   │   ├── data_access.py          # B, giữ nguyên
│   │   │   ├── baselines.py            # B, giữ nguyên
│   │   │   ├── evaluation.py           # B, giữ nguyên
│   │   │   ├── compare_models.py       # B, giữ nguyên
│   │   │   ├── final_test.py           # B, giữ nguyên
│   │   │   ├── lightgbm_model.py       # [SỬA] chỉ fit/predict/evaluate
│   │   │   └── ets_model.py            # [GIỮ NGUYÊN] C3 sẽ làm sau
│   │   └── saved_models/               # lưu model C5 sau, không commit tùy tiện
│   ├── scripts/
│   │   ├── training.py                 # [SỬA] CLI C2/C3 chung
│   │   ├── evaluate.py                 # dự kiến C4, hiện không sửa
│   │   └── forecast.py                 # dự kiến C6, hiện không sửa
│   ├── simulation/                     # D, giữ nguyên
│   └── ledger/                         # E, giữ nguyên
├── tests/
│   ├── test_role_b_pipeline.py         # B, giữ nguyên
│   ├── test_role_c_lightgbm.py         # C2, giữ nguyên
│   └── test_role_c_structure.py        # [MỚI]
├── docs/
│   ├── algorithms/                     # tài liệu thuật toán (viết tiếp C7)
│   └── ROLE_C_STRUCTURE.md             # [MỚI] file này
├── notebooks/                          # thực nghiệm, không phải source chạy chính
├── report/                             # kết quả trình bày
├── backend/                            # E
└── frontend/                           # F
```

## 3. Các thay đổi được phép

| File | Thao tác | Lý do |
|---|---|---|
| `smartstock/model/features.py` | thêm mới | tách code tạo lag/rolling/calendar khỏi thuật toán |
| `smartstock/model/algorithms/lightgbm_model.py` | cập nhật | giữ nguyên hàm `train_and_predict`, `run_lightgbm`, `main`; re-export hàm feature để không vỡ test/import cũ |
| `smartstock/scripts/training.py` | cập nhật từ placeholder | một CLI chuẩn; C3 sau này chỉ cần thêm `run_ets()` |
| `tests/test_role_c_structure.py` | thêm mới | bảo đảm tương thích API và CLI |
| `docs/ROLE_C_STRUCTURE.md` | thêm mới | hợp đồng tổ chức source |

**Không bao gồm C3 ETS**, không ghi kết quả giả làm đã chạy trên máy bạn.

## 4. Lệnh chạy

```powershell
python -m pytest tests/test_role_c_lightgbm.py tests/test_role_c_structure.py -q
python -m pytest -q

# Điểm chạy chính thức C2 (PowerShell tại root)
python -m smartstock.scripts.training --model lightgbm --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"

# Điểm chạy cũ vẫn dùng được
python -m smartstock.model.algorithms.lightgbm_model --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
```

Kiểm tra bảng MAE/WAPE Validation LightGBM sau refactor phải tương đương lần chạy trước: MAE xấp xỉ **6,076129**, WAPE xấp xỉ **10,775348%** trên cùng dữ liệu Kaggle, cấu hình và phiên bản thư viện. Kết quả phải được chạy lại, không tự xem là đã đạt.

## 5. Bước C3 sau khi tái cấu trúc

1. Triển khai **duy nhất** `smartstock/model/algorithms/ets_model.py` và `tests/test_role_c_ets.py`.
2. Tái sử dụng `data_access.load_splits()` và `evaluation.py` của B.
3. ETS dùng lịch sử `date, store, item, sales`, không bắt buộc dùng đặc trưng LightGBM.
4. Xuất file `role_c_ets_predictions.csv` đúng schema `store,item_id,origin_date,forecast_date,horizon,model_name,predicted_sales`.
5. Dùng `python -m smartstock.scripts.training --model ets --source kaggle ...` sau khi `run_ets()` đã có.
6. Dùng `compare_models.py` so sánh 4 mô hình trên đúng 37.380 mẫu Validation; Test giữ riêng.

## 6. Cách ghi Git

Chỉ stage 5 file đã nêu, kiểm tra `git diff --cached --name-only` và `git diff --cached --check`, chạy tests trước khi commit. CSV Kaggle và kết quả processed không đưa lên Git.

**Lưu ý về đồng bộ:** đây là bản refactor dựa trên `lightgbm_model.py` C2 đã cung cấp trước đó. Nếu file C2 trên máy có chỉnh sửa mới của bạn hoặc `smartstock/scripts/training.py` không còn là placeholder, **không ghi đè**. So sánh diff và tích hợp thủ công trước.

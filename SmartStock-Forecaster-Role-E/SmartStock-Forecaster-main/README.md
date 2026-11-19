# SmartStock-Forecaster

Dự báo nhu cầu theo ngày và đề xuất bổ sung hàng cho một nhóm mặt hàng tại một điểm bán.

Hướng chính: AI dự đoán (dự báo nhu cầu). Sổ kho nhập-xuất chỉ là module hỗ trợ tối thiểu.

## Cấu trúc

- `smartstock/`: code chính (dữ liệu, mô hình, mô phỏng tồn kho, sổ kho, các bước chạy)
- `backend/`, `frontend/`: API và dashboard
- `notebooks/`: thực nghiệm theo thứ tự 01 EDA, 02 baseline, 03 mô hình, 04 mô phỏng
- `docs/`: kế hoạch nhóm, thiết kế (`design/`), tài liệu từng phương pháp (`algorithms/`)
- `report/eval_result/`: kết quả tổng hợp nộp cho cô
- `tests/`: kiểm thử

## Dữ liệu

Dữ liệu không nằm trong repo. Mỗi thành viên tự:

1. Đăng ký Kaggle, vào cuộc thi Store Item Demand Forecasting Challenge
   (https://www.kaggle.com/c/demand-forecasting-kernels-only) và đồng ý Rules.
2. Tải `train.csv` và đặt vào `smartstock/data/raw_data/train.csv`.

Không đưa `train.csv` hay dữ liệu phái sinh từ nó lên Git. Chỉ dữ liệu mô phỏng do nhóm tự sinh
(trong `smartstock/data/sample/`) và kết quả tổng hợp mới được đưa lên.

## Cài đặt

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Kiểm thử

```
pytest
```

## Quy ước làm việc

- Mỗi người làm trên nhánh riêng (`feature/...`), không push thẳng vào `main`.
- Gộp vào `main` bằng Pull Request có người duyệt.
## Backend & sổ kho tối thiểu (Role E)

- Cài dependencies: `python -m pip install -r requirements.txt`
- Chạy API: `python -m uvicorn backend.api:app --reload`
- Swagger: `http://127.0.0.1:8000/docs`
- Tài liệu bàn giao: [`docs/ROLE_E_STEP1.md`](docs/ROLE_E_STEP1.md)
- API contract: [`docs/design/API_DRAFT.md`](docs/design/API_DRAFT.md)

Forecast API đọc artifact do Role C xuất tại `smartstock/data/processed/forecast_7d.csv` (có thể đổi bằng `SMARTSTOCK_FORECAST_CSV`). Sổ kho SQLite mặc định được tạo tại `smartstock/data/processed/inventory.sqlite3`. Đây là dữ liệu tồn kho mô phỏng/vận hành, không phải tồn kho thực từ dữ liệu Kaggle.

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
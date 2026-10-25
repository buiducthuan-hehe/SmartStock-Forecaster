# SmartStock-Forecaster

Dự báo nhu cầu theo ngày và đề xuất bổ sung hàng cho một nhóm mặt hàng.

## Hướng dẫn cài đặt và chạy dự án

Xem hướng dẫn chi tiết tại [docs/SETUP.md](docs/SETUP.md).

Thành viên cần tải dữ liệu từ Kaggle và chạy
lần lượt 3 Notebook theo hướng dẫn.

## Cách tải dữ liệu
Dữ liệu không nằm trong repo. Mỗi thành viên tự:
1. Đăng ký Kaggle, vào cuộc thi Store Item Demand Forecasting Challenge
   (https://www.kaggle.com/c/demand-forecasting-kernels-only) và đồng ý Rules.
2. Tải train.csv và đặt vào data/raw/train.csv

## Cài đặt
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
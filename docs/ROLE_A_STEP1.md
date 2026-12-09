# Vai trò A — Bước 1: Data Collection

## Trạng thái
Mẫu triển khai A1, **chưa ghi đè vào repo của nhóm**. Trước khi copy hãy đọc
`smartstock/data/scripts/data_collection.py` hiện tại, sao lưu nếu file đã có logic.

## Tệp cung cấp
- `smartstock/data/scripts/data_collection.py`: Hàm đọc và kiểm tra schema.
- `smartstock/tests/test_role_a_data_collection.py`: Kiểm thử hàm đọc.

## Cách chạy (PowerShell tại thư mục gốc repo)
```powershell
Test-Path .\smartstock\data\raw_data\train.csv
python -m smartstock.data.scripts.data_collection
python -m pytest smartstock/tests/test_role_a_data_collection.py -q
```

## Kỳ vọng trên dữ liệu Kaggle chính thức
- rows = 913000; columns = [date, store, item, sales]
- stores = 10; items = 50
- first_date = 2013-01-01; last_date = 2017-12-31
- missing_cells = 0, duplicate_keys = 0, negative_sales = 0

`zero_sales` được thống kê chứ không tự xóa.

## Phạm vi của bước này
Đã làm: kiểm tra file tồn tại, schema, parse ngày, chuyển kiểu số nguyên,
tổng hợp tình trạng null/trùng/doanh số âm và kiểm thử các lỗi nhập dữ liệu.

Chưa làm: lọc cửa hàng, xử lý trùng/âm/ngày thiếu, chia thời gian, tạo feature
7 ngày và kiểm thử không rò rỉ dữ liệu. Chuyển sang A2 sau khi A1 chạy đạt.

## Quy định Git
Không commit `train.csv`. Cập nhật .gitignore nếu cần:
```gitignore
smartstock/data/raw_data/*.csv
smartstock/data/processed/*.csv
smartstock/data/processed/*.json
```

Không thay `config.py`, `data_cleaning.py` hay code mô hình trong bước này.

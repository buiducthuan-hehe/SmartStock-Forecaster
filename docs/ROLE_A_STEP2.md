# A2 – Data Cleaning (SmartStock-Forecaster)

Bước A1 đã được kiểm thử thực tế (`5 passed`, `913000` dòng). A2 mở rộng **xác thực chất lượng dữ liệu**, chưa thực hiện A3/A4/A5.

## Các file trong ZIP
- `smartstock/data/scripts/data_cleaning.py` – `audit_sales_data()` và `clean_sales_data()`.
- `smartstock/tests/test_role_a_data_cleaning.py` – 8 bài kiểm thử.

## Tính đúng đắn
- Báo lỗi nếu thiếu cột, bảng trống, ngày hoặc số không hợp lệ, trùng `(date,store,item)`, doanh số âm, mã cửa hàng/mặt hàng <= 0, hoặc thiếu ngày theo panel cân bằng.
- Thống kê nhưng **không xóa** doanh số bằng 0.
- Không tự drop, impute, nội suy hay lấy dữ liệu tương lai; xuất DataFrame đã xác thực và sắp xếp.
- Phương pháp kiểm tra ngày thiếu giả định mọi chuỗi có cùng mốc ngày bắt đầu và kết thúc. Điều này phù hợp bộ Kaggle đang dùng; sản phẩm thực tế ra mắt giữa kỳ cần quy tắc khác.

## Các lệnh kiểm tra từ thư mục gốc
```powershell
python -m pytest smartstock/tests/test_role_a_data_cleaning.py -q
python -m smartstock.data.scripts.data_cleaning
```
Nếu cùng A1, chạy tổng:
```powershell
python -m pytest smartstock/tests/test_role_a_data_collection.py smartstock/tests/test_role_a_data_cleaning.py -q
```

## Ghi chú tích hợp
Trước khi copy, xem `smartstock/data/scripts/data_cleaning.py`: nếu đã có hàm thật của nhóm, **không ghi đè** mà đối chiếu và hợp nhất. Chỉ copy trực tiếp nếu file vẫn chỉ là docstring placeholder. Không commit CSV.

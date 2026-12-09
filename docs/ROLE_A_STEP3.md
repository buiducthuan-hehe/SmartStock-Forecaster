# A3 – Data Selection (SmartStock-Forecaster)

## Mục đích

Chọn cửa hàng 1 và 20 mặt hàng (1..20) theo lựa chọn đã thử nghiệm trong EDA.
Nhóm cần chốt chính thức cấu hình trước khi triển khai mô hình dự báo.

A3 không tạo lag/rolling hay huấn luyện mô hình; phần đó thuộc A5/C.

## Bảo vệ code của nhóm

Đây là module **mới** `smartstock/data/scripts/data_selection.py`. Không ghi đè
`data_collection.py`, `data_cleaning.py`, `config.py` hay Notebook của ai khác.

## Chuẩn bị

Giữ Kaggle CSV trong:

`smartstock/data/raw_data/train.csv`

Phải chạy A1/A2 đạt trước khi A3.

## Lệnh chạy tại thư mục gốc

```powershell
python -m pytest smartstock/tests/test_role_a_data_selection.py -q
python -m smartstock.data.scripts.data_selection
```

Kỳ vọng trên Kaggle chính thức:
- `store_id = 1`
- `items = 20`
- `days_per_item = 1826`
- `rows = 36520`
- `min_date = 2013-01-01`, `max_date = 2017-12-31`
- `A3 PASSED | Selected rows: 36520`

Đầu ra: `smartstock/data/processed/store1_items20.csv` (không commit).

Nếu cần chốt phạm vi khác, ví dụ chỉ chọn 10 mặt hàng:

```powershell
python -m smartstock.data.scripts.data_selection --store 1 --item-start 1 --item-end 10 --output smartstock/data/processed/store1_items10.csv
```

## Kiểm tra Git trước commit

```powershell
git status --short
git check-ignore -v smartstock/data/processed/store1_items20.csv
```

Chỉ commit source `.py`, bài test và tài liệu `.md` sau khi chạy đạt.

## Bước kế tiếp A4

Chuẩn hóa tách Train 2013–2016, Validation 01–09/2017 và Test 10–12/2017.
Test chỉ dành cho đánh giá cuối; không dùng để chọn mô hình.

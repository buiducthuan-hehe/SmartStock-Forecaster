# A4 – Time Split (SmartStock-Forecaster)

## Mục tiêu
Chuyển logic `notebooks/02_time_split.ipynb` thành module Python chạy lại được.
**Không chia ngẫu nhiên**, không tạo lag/rolling trên toàn bộ bảng trước khi split,
không dùng Test để lựa chọn mô hình.

## Đầu vào

- File từ A3: `smartstock/data/processed/store1_items20.csv`
- Cấu trúc: `date`, `store`, `item`, `sales`.
- Mặc định: cửa hàng 1, mặt hàng 1–20; 36.520 dòng, đủ 1.826 ngày/mặt hàng.
- Nếu nhóm thay đổi phạm vi, cần đồng bộ cấu hình ở A3 và A4.

## Quy tắc chia

| Tập | Khoảng ngày (bao gồm hai đầu) | Số ngày | 20 item x ngày |
|---|---|---:|---:|
| Train | 2013-01-01 đến 2016-12-31 | 1.461 | 29.220 |
| Validation | 2017-01-01 đến 2017-09-30 | 273 | 5.460 |
| Test nội bộ | 2017-10-01 đến 2017-12-31 | 92 | 1.840 |

- Thứ tự các cột CSV: `date,store,item,sales`.
- Dữ liệu được sắp xếp theo `store,item,date`.
- Không có dòng bị bỏ hoặc chồng lấn, tất cả mặt hàng xuất hiện ở mỗi tập.
- Dùng cả các quan sát Train làm **lịch sử** để forecast những ngày đầu Validation; không
  được sử dụng doanh số sau mốc dự báo trong features hoặc rolling-origin.

## Chạy trên máy của thành viên A

Chạy ở Terminal VS Code tại thư mục gốc repo (đã kích hoạt venv):

```powershell
python -m smartstock.data.scripts.data_selection
python -m pytest smartstock/tests/test_role_a_time_split.py -q
python -m smartstock.data.scripts.time_split
```

**Kết quả kỳ vọng:**

```text
A3 PASSED | Selected rows: 36520
A4 PASSED | Train: 29220 | Validation: 5460 | Test: 1840
```

## Các file sinh ra (không commit)

```text
smartstock/data/processed/
├── store1_items20.csv          # A3
├── train_2013_2016.csv         # A4
├── val_2017_01_09.csv          # A4
├── test_2017_10_12.csv         # A4
└── time_split_manifest.json    # Số dòng, khoảng ngày, SHA256
```

`time_split_manifest.json` có mã SHA256 để các thành viên đối chiếu đầu vào
và kết quả tạo lại; không được coi là bằng chứng đủ cho mô hình không bị leakage.

## Bàn giao cho B và C

- B dùng Train/Validation và cùng các mốc rolling-origin để tạo 2 baseline 7 ngày.
- C dùng cùng Train/Validation để chọn LightGBM/ETS, tạo feature theo **thời điểm dự báo**.
- Test là tập nội bộ *đã có nhãn*, chỉ mở để đánh giá cuối khi phương pháp và
  tham số đã chốt; khác với `test.csv` không nhãn của cuộc thi Kaggle.
- Không đưa dữ liệu CSV hoặc JSON manifest sinh ra vào GitHub; mỗi người
  tự tải dữ liệu và chạy A1→A2→A3→A4 theo hướng dẫn.

## Phạm vi bước A4

Chỉ thêm module chia thời gian và tests. Không chỉnh sửa `config.py`, `data_collection.py`,
`data_cleaning.py`, `data_selection.py`, model hoặc notebooks khác.

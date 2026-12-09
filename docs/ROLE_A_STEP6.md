# ROLE A — BƯỚC A6: KIỂM THỬ TÍCH HỢP

## Mục tiêu

Kiểm tra **một luồng thống nhất** từ CSV Kaggle đến tập dữ liệu cho B/C:

`A1 đọc` → `A2 kiểm tra/làm sạch` → `A3 lọc Store/Item` → `A4 Train/Val/Test` → `A5 Feature 7 ngày` → `A6 xác minh`.

**Chưa huấn luyện mô hình, chưa dùng Test để chọn mô hình.** A6 đọc file Test từ A4 **chỉ để xác minh ranh giới và bảo toàn số dòng**, không đưa Test vào tạo feature A5.

## File mới (không ghi đè file cũ)

- `smartstock/data/scripts/verify_role_a.py` — tái chạy A1–A5, kiểm tra dữ liệu và ghi báo cáo A6.
- `smartstock/tests/test_role_a_integration.py` — test tích hợp bằng dữ liệu giả lập, không cần file Kaggle.
- `docs/ROLE_A_STEP6.md` — tài liệu này.

## Cách chạy — PowerShell tại thư mục gốc

Đảm bảo `smartstock/data/raw_data/train.csv` có trên máy và `venv` đang được kích hoạt.

```powershell
python -m pytest smartstock/tests/test_role_a_integration.py -q
python -m pytest smartstock/tests/test_role_a_data_collection.py smartstock/tests/test_role_a_data_cleaning.py smartstock/tests/test_role_a_data_selection.py smartstock/tests/test_role_a_time_split.py smartstock/tests/test_role_a_forecast_features.py smartstock/tests/test_role_a_integration.py -q
python -m smartstock.data.scripts.verify_role_a
```

Dòng cuối mong đợi:

```text
A6 PASSED | Selected: 36520 | Train: 29220 | Validation: 5460 | Test: 1840 | Train features: 199780 | Val features: 37380
```

**Tùy chọn kiểm tra khả năng tái lập nghiêm ngặt**: chạy lại A1–A5 lần thứ hai tại thư mục tạm rồi so SHA256 tất cả CSV (chạy lâu hơn):

```powershell
python -m smartstock.data.scripts.verify_role_a --check-repeat
```

Nếu lệnh mặc định báo `A6 FAILED`, không commit vội. Đọc thông báo cụ thể và sửa nguyên nhân (thiếu CSV, sai dữ liệu, thay nhầm module...).

## Những điều được kiểm tra

1. Bản ghi chọn đúng Store 1/Item 1–20 và khoảng 2013–2017.
2. Không có doanh số âm, null hoặc khóa `(date,store,item)` trùng.
3. A3 = tổng Train + Validation + Test; thời gian đúng và mỗi mặt hàng đủ ngày.
4. Hash SHA256 trong manifest A4/A5 trùng với file CSV được sinh.
5. Hợp đồng dữ liệu dự báo có đủ horizon 1–7, đúng origin/forecast_date.
6. `target_sales` khớp doanh số thuộc chính phân vùng được đánh giá.
7. `target_sales` không nằm trong danh sách feature đầu vào mô hình.
8. Lag/rolling được kiểm tra đối chiếu với các ngày đã có tại origin (lấy mẫu nhiều origin của từng mặt hàng).
9. Không tạo file feature cho tập Test.
10. Có thể bật `--check-repeat` để đối chiếu toàn bộ hash CSV của hai lần chạy.

**Giới hạn:** Kiểm tra lag/rolling trên các mẫu đại diện và các quy tắc đã khai báo, không thể thay thế review độc lập quy trình modeling/backtest của B và C.

## Đầu ra

Trong `smartstock/data/processed/`:

- `store1_items20.csv`
- `train_2013_2016.csv`
- `val_2017_01_09.csv`
- `test_2017_10_12.csv`
- `train_features_7d.csv`
- `val_features_7d.csv`
- `time_split_manifest.json`
- `feature_manifest.json`
- `role_a_verification.json` (báo cáo A6)

**Không commit bất kỳ file CSV/JSON nào trong `processed/`**, chỉ commit source `.py`, tests và docs.

## Bàn giao người B và C sau A6

- Người **B** dùng các file A4 đã chuẩn hóa cùng quy tắc backtest 7 ngày để tính Last Value / Seasonal Naive và MAE/WAPE. Không lấy feature A5 làm tiêu chí bắt buộc cho baseline.
- Người **C** dùng A5 `train_features_7d.csv` và `val_features_7d.csv` để huấn luyện/đánh giá LightGBM theo `MODEL_FEATURE_COLUMNS`; không cho `target_sales`, `origin_date`, `forecast_date` vào đầu vào mô hình.
- Dữ liệu Kaggle gốc phải được mỗi thành viên tải lại theo quy định nguồn, sau đó chạy pipeline A1–A6. Đối chiếu `role_a_verification.json` và kết quả test.

## Git (sau khi test A6 đạt)

```powershell
git branch --show-current
git status
git check-ignore -v smartstock/data/processed/role_a_verification.json
git add smartstock/data/scripts/verify_role_a.py smartstock/tests/test_role_a_integration.py docs/ROLE_A_STEP6.md
git diff --cached --name-only
git diff --cached --check
git commit -m "test(data): verify end-to-end role A pipeline"
git push -u origin HEAD
```

Nếu report không bị ignore, cần thêm `smartstock/data/processed/` vào `.gitignore` trước khi commit. Chỉ merge qua Pull Request sau khi kiểm tra không có dữ liệu gốc và các thành viên liên quan review.

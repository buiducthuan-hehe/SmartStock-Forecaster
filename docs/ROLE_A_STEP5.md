# A5 — Feature Engineering cho SmartStock (dự báo 7 ngày)

## 1. Mục tiêu

Chuyển doanh số quá khứ đã được A4 chia theo thời gian thành các mẫu học máy để
**C** huấn luyện LightGBM; **B** kiểm tra sự công bằng của rolling backtest.

A5 **không tự huấn luyện mô hình**. Không thay thế `feature_engineering.py` đang có
của nhóm, mà tạo một module riêng `forecast_features.py` để đối chiếu trước khi tích hợp.

## 2. Khái niệm: origin, target và horizon

- `origin_date`: cuối ngày vừa quan sát được doanh số (as-of).
- `forecast_date`: ngày cần dự báo; nằm sau `origin_date`.
- `horizon`: số ngày từ origin đến forecast_date, từ 1 đến 7.
- `target_sales`: **nhãn thật**, chỉ dùng để huấn luyện/đánh giá. **Không cho vào X**.

Ví dụ: cuối ngày **31/12/2016**, dự báo **01–07/01/2017**.

- `lag_1`: số bán của **31/12/2016** (ngày gần nhất đã biết).
- `lag_7`: số bán của **25/12/2016** (ngày thứ 7 gần nhất).
- `rolling_mean_7`: trung bình **25–31/12/2016**.
- `target_day_of_week`: thứ của ngày cần dự báo, biết trước từ lịch.

Điều quan trọng: trong **cả 7 mẫu từ cùng một origin**, các lag và rolling
**không thay đổi**. Chỉ horizon và đặc trưng lịch ngày dự báo thay đổi.
Không được `shift(1)` theo `forecast_date` rồi dùng sale của ngày 01/01/2017
để dự báo ngày 02/01/2017 từ origin 31/12/2016.

## 3. Nguồn và đầu ra

A4 cần có:

- `smartstock/data/processed/train_2013_2016.csv`
- `smartstock/data/processed/val_2017_01_09.csv`

A5 tạo (không commit):

- `smartstock/data/processed/train_features_7d.csv`
- `smartstock/data/processed/val_features_7d.csv`
- `smartstock/data/processed/feature_manifest.json`

A5 **không đọc Test**; Test phải giữ nguyên cho đánh giá cuối cùng.

## 4. Chạy trên PowerShell tại thư mục gốc

```powershell
python -m pytest smartstock/tests/test_role_a_forecast_features.py -q
python -m smartstock.data.scripts.forecast_features
```

Với Store 1, Item 1–20:

- Train: 199.780 samples (1.427 origins/mặt hàng × 7 × 20).
- Validation: 37.380 samples (267 origins/mặt hàng × 7 × 20).

Tại Validation, sau mỗi origin mới, được sử dụng doanh số **đã quan sát**
tại các ngày Validation trước đó; đây là đánh giá rolling-origin cập nhật hằng ngày.
Nếu kịch bản là dự báo trọn 9 tháng chỉ từ 31/12/2016 thì phải dùng quy trình
khác; không dùng kết quả rolling-origin này để đại diện cho kịch bản đó.

## 5. Giao kèo cho B / C

Các cột input cho model phải là `MODEL_FEATURE_COLUMNS` được định nghĩa trong
`forecast_features.py`. Không đưa `target_sales`, `forecast_date` hoặc
`origin_date` trực tiếp vào bộ đặc trưng số; hai cột ngày dùng để kiểm tra
phân chia thời gian và tổ chức cửa sổ đánh giá.

B/C cần dùng **cùng origin, item, horizon** khi so sánh baseline với mô hình AI.
Không trộn hàng dự báo bằng `train_test_split` ngẫu nhiên; không tối ưu theo Test.

Khi huấn luyện LightGBM, một lựa chọn là dùng một mô hình toàn cục nhận thêm
`horizon` và `item` hoặc 7 mô hình riêng theo horizon. Thành viên C quyết định
sau khi đối chiếu với thiết kế mô hình hiện tại.

## 6. Checklist

- [ ] Kiểm tra code `feature_engineering.py` hiện tại của nhóm.
- [ ] Copy **thêm** file `forecast_features.py` (không ghi đè file cũ).
- [ ] Chạy test A5 và xem kết quả.
- [ ] Chạy A5 bằng Train/Val từ A4; xác nhận số lượng dòng.
- [ ] Kiểm tra `target_sales` không nằm trong model features.
- [ ] Chạy test toàn project; nếu test nhóm khác lỗi thì xác định rõ nguyên nhân.
- [ ] Review giao kèo đầu vào với B/C trước khi merge.
- [ ] Commit chỉ code/test/docs A5, không commit CSV/manifest.

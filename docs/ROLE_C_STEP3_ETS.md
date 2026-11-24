# C3 – ETS dự báo 7 ngày cho SmartStock-Forecaster

## Mục tiêu

Bổ sung mô hình **Holt–Winters additive trend + additive weekly seasonality**, thuộc nhóm **ETS**: error/level/trend/seasonal dạng cộng, chu kỳ tuần `seasonal_periods=7`.

- Fit **một mô hình cho mỗi item chỉ trên Train (2013–2016)**.
- Tối ưu hệ số `smoothing_level`, `smoothing_trend`, `smoothing_seasonal` từ Train với `statsmodels`.
- Trong Validation, giữ nguyên hệ số học được, chỉ cập nhật level/trend/seasonal bằng `sales` đã biết **đến `origin_date`**. Không fit lại hay dùng nhãn của 7 ngày tương lai.
- Xuất đúng **37.380** dòng Validation có 20 items × 267 origins × 7 horizons, giống tham chiếu của B. Dự báo được chặn không âm.

## Đầu vào

Dùng `smartstock.model.algorithms.data_access.load_splits()` của B: Train, Validation, `val_features` (chứa mốc `origin_date` và `forecast_date`). Không sử dụng Test.

## Cách chạy trên Windows/PowerShell

Tại thư mục gốc repo, sau khi chạy test:

```powershell
python -m pytest tests/test_role_c_ets.py -q
python -m pytest -q
```

Khi có Kaggle train.csv ở Downloads:

```powershell
python -m smartstock.model.algorithms.ets_model --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
```

Hoặc đã chạy pipeline A và có đủ file train/val/val_features:

```powershell
python -m smartstock.model.algorithms.ets_model --source role_a
```

Đầu ra trong `smartstock/data/processed/`:
- `role_c_ets_predictions.csv` có các cột `store,item_id,origin_date,forecast_date,horizon,model_name,predicted_sales`.
- `role_c_ets_train_params.csv` ghi smoothing parameters của 20 ETS đã fit, không dùng Test.

Kết quả mong muốn: `C3 PASSED | Trained series: 20 | Validation: 37380` và bảng MAE/WAPE thực tế.

## So sánh 4 mô hình cùng người B

```powershell
python -m smartstock.model.algorithms.compare_models --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv" --predictions smartstock/data/processed/role_c_lightgbm_predictions.csv --predictions smartstock/data/processed/role_c_ets_predictions.csv
```

Điều kiện: đã chạy LightGBM trên cùng dữ liệu. Lệnh này sẽ sinh benchmark 4 mô hình: `Last_Value`, `Seasonal_Naive`, `LightGBM`, `ETS`.

## Những gì cần hiểu để vấn đáp

- **ETS**: Exponential smoothing; dự báo từ **level**, **trend**, **seasonality**.
- `smoothing_level` (alpha): mức cập nhật level theo quan sát mới.
- `smoothing_trend` (beta): mức cập nhật xu hướng.
- `smoothing_seasonal` (gamma): mức cập nhật mùa vụ trong tuần.
- **Cách tránh leakage:** fit trên Train, khi dự báo từ origin nào thì chỉ cập nhật dữ liệu quan sát đến origin đó.
- **Khác LightGBM:** ETS mỗi chuỗi mặt hàng là một mô hình thời gian riêng; LightGBM học mô hình cây trên dữ liệu feature của nhiều mặt hàng và horizon.
- **Lưu ý:** Các mốc Validation chồng lấn; không được coi 37.380 dự báo là 37.380 ngày độc lập.

## Lưu ý Git

Chỉ commit code, test, tài liệu; không commit `train.csv`, file dự báo, file tham số dữ liệu trong `processed/`. Phải có kết quả kiểm thử thực tế trên máy trước khi tạo PR.

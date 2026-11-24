# SmartStock – Kết quả Validation: Baseline, LightGBM, ETS

Dữ liệu chính thức: **Kaggle Store Item Demand Forecasting Challenge (`train.csv`)**. Phạm vi Store 1, Item 1–20. Mô hình dự báo 7 ngày, đánh giá rolling-origin trên Validation 2017-01-01 đến 2017-09-30.

- Train: 2013–2016, 29.220 doanh số lịch sử.
- Validation: 01–09/2017, 5.460 doanh số lịch sử.
- **37.380 dự báo** = 267 origins × 20 mặt hàng × 7 horizons; các mốc forecast chồng lấn.
- **Không sử dụng Test** 10–12/2017 để chọn mô hình hay lấy số liệu bên dưới.

## Kết quả MAE và WAPE

| Mô hình | Số dự báo | MAE | WAPE (%) | Xếp hạng WAPE |
|---|---:|---:|---:|---:|
| **LightGBM** | 37.380 | **6,076129** | **10,775348** | **1** |
| **ETS (Holt-Winters additive)** | 37.380 | **6,552357** | **11,619886** | **2** |
| Seasonal Naive | 37.380 | 8,520840 | 15,110775 | 3 |
| Last Value | 37.380 | 11,655725 | 20,670150 | 4 |

Các bảng trên được chạy bằng `smartstock.model.algorithms.compare_models` trong môi trường kiểm tra với file Kaggle chính thức. LightGBM trùng với kết quả trên Terminal của người C đã cung cấp; ETS cần được người C chạy lại trên máy và ghi log kiểm thử trước khi merge.

**Kết luận tạm thời:** LightGBM là ứng viên tốt nhất trên Validation. Chưa kết luận chất lượng tổng quát trên Test cuối. Không dùng Test để điều chỉnh hoặc chọn mô hình.

## Ghi chú kỹ thuật về ETS

ETS triển khai seasonal additive 7 ngày và additive trend. Mỗi item có một bộ tham số học chỉ trên Train; các trạng thái level/trend/seasonal được cập nhật trực tuyến từ doanh số đã biết đến `origin_date` ở mỗi lần đánh giá Validation. Không fit lại trên Validation. Điều này làm cho cả 37.380 dự báo có thể tạo nhanh mà không cần tối ưu lại mô hình hàng nghìn lần.

## Lệnh tái tạo so sánh

```powershell
python -m smartstock.model.algorithms.lightgbm_model --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
python -m smartstock.model.algorithms.ets_model --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
python -m smartstock.model.algorithms.compare_models --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv" --predictions smartstock/data/processed/role_c_lightgbm_predictions.csv --predictions smartstock/data/processed/role_c_ets_predictions.csv
```

`benchmark_metrics_overall.csv` và các đầu ra khác sẽ nằm tại `smartstock/data/processed/` (không commit dữ liệu phái sinh).

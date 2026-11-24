# Baseline dự báo — Last Value & Seasonal Naive

> **Phụ trách:** B — Baseline & Evaluation
> **Mã nguồn đã đối chiếu:** [`baselines.py`](../../smartstock/model/algorithms/baselines.py), [`data_access.py`](../../smartstock/model/algorithms/data_access.py), [`evaluation.py`](../../smartstock/model/algorithms/evaluation.py).
> **Phạm vi:** Store 1, Item 1–20; dự báo từ 1 đến 7 ngày.

## Mục tiêu

Tạo hai phương pháp dự báo đơn giản làm **mốc so sánh (baseline)**, để kiểm tra LightGBM/ETS có thực sự tốt hơn cách dự báo dễ nhất hay không. Baseline **không phải mô hình AI cần huấn luyện tham số**.

## Cách hoạt động

Quy ước: `origin_date = t` là ngày cuối cùng đã biết doanh số; `forecast_date = t + h`, `horizon = h` (h = 1..7).

| Phương pháp | Cách dự đoán | Công thức |
|---|---|---|
| **Last Value** | Lấy doanh số **ngay tại ngày origin** cho mọi ngày tương lai. | `y_hat(t+h) = y(t)` |
| **Seasonal Naive** | Lấy doanh số **cùng thứ của tuần trước** so với ngày cần dự báo. | `y_hat(t+h) = y(t+h-7)` |

**Ví dụ:** Ở origin Chủ nhật 01/01, muốn dự báo thứ Hai tuần tới (`h=1`), Seasonal Naive lấy số bán của **thứ Hai tuần vừa qua** (`forecast_date - 7`); không dùng số bán ở ngày tương lai. Với `h=7`, ngày tra cứu chính là `origin_date`.

### Luồng xử lý đúng theo code

1. `data_access.load_splits(include_test=False, ...)` lấy `train`, `val` và `val_features` từ file A hoặc tái tạo từ Kaggle.
2. `generate_baseline_predictions()` kiểm tra các cột bắt buộc, số liệu âm, ngày trùng, nhãn Validation có khớp dữ liệu gốc không.
3. Ghép lịch sử `train + val` để tra doanh số **đã biết đến từng origin**; lấy `Last_Value` bằng `origin_date` và `Seasonal_Naive` bằng `forecast_date - 7`.
4. `predictions_to_long()` đổi bảng dự báo từ dạng rộng thành schema chung của B/C (`model_name`, `predicted_sales`).
5. `evaluate_predictions()` gọi `evaluate_long()` để tính MAE/WAPE tổng thể và theo item/horizon.
6. `run_baseline_evaluation()` ghi các file dự báo, metrics và bộ benchmark vào `smartstock/data/processed/`.

## Tham số quan trọng

| Tham số / cột | Ý nghĩa trong code |
|---|---|
| `origin_date` | Ngày cuối cùng được phép biết doanh số khi ra dự báo |
| `forecast_date` | Ngày cần dự báo |
| `horizon` | 1..7 ngày; phải bằng `forecast_date - origin_date` |
| `store`, `item` | Khóa chuỗi doanh số |
| `target_sales` / `actual_sales` | Nhãn thật **chỉ dùng kiểm tra/đánh giá**, không phải dữ liệu tương lai làm dự báo |

Hai baseline không có `learning_rate`, `n_estimators` hay giai đoạn `fit`.

## Dữ liệu và đặc trưng dùng

- Nguồn: Kaggle `train.csv` gồm `date`, `store`, `item`, `sales` hoặc ba file Train/Validation/Validation Features của A.
- Split: Train **2013-01-01 → 2016-12-31**; Validation **2017-01-01 → 2017-09-30**; **Test không dùng**.
- Trên Validation: **267 origins × 20 items × 7 horizons = 37.380 dự báo cho mỗi baseline**.
- Chỉ dùng doanh số đã xuất hiện tại hoặc trước `origin_date`; không dùng đặc trưng được tính từ tương lai.

## Kết quả

Kết quả thực tế trên Validation mà nhóm đã chạy (mỗi mô hình 37.380 dòng):

| Baseline | MAE ↓ | WAPE ↓ |
|---|---:|---:|
| Last Value | 11.655725 | 20.670150% |
| Seasonal Naive | **8.520840** | **15.110775%** |

`MAE = mean(abs(actual - predicted))`; `WAPE = sum(abs(actual-predicted)) / sum(abs(actual)) × 100` (mẫu số bằng 0 thì WAPE là NaN theo `evaluation.py`). **Sai số càng thấp càng tốt**. Chi tiết: [`docs/baseline_results.md`](../baseline_results.md) và [`docs/ROLE_C_VALIDATION_RESULTS.md`](../ROLE_C_VALIDATION_RESULTS.md).

## Lệnh chạy và kiểm thử

```powershell
python -m smartstock.model.algorithms.baselines --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
python -m pytest tests/test_role_b_pipeline.py -q
```

Đầu ra: `baseline_predictions_wide.csv`, `baseline_predictions_long.csv`, `baseline_metrics_*.csv`, `benchmark_baseline_*.csv/json/md` trong `smartstock/data/processed/`.

## Hạn chế

- Last Value không nhận biết xu hướng hoặc mùa vụ.
- Seasonal Naive chỉ lặp lại tuần trước, không học tương tác giữa item, ngày lễ hoặc biến động dài hạn.
- Dùng để so sánh chứ không phải phương pháp tối ưu tồn kho; dữ liệu Kaggle là **doanh số**, không có tồn kho thật.

**Khi cô hỏi:** *Vì sao phải có baseline?* → Để chứng minh mô hình C cải thiện thực sự, trên **cùng** tập Validation và **cùng** cách tính MAE/WAPE.

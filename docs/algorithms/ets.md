# ETS (Holt–Winters) — Dự báo chuỗi thời gian theo tuần

> **Phụ trách:** C — Forecasting Models
> **Code đã đối chiếu:** [`ets_model.py`](../../smartstock/model/algorithms/ets_model.py), [`data_access.py`](../../smartstock/model/algorithms/data_access.py), [`evaluation.py`](../../smartstock/model/algorithms/evaluation.py).
> **Trạng thái:** Đã chạy Validation và so sánh với LightGBM/Baseline.

## Mục tiêu

Dùng **Exponential Smoothing (Holt–Winters)** để dự báo doanh số **7 ngày kế tiếp** dựa trên mức doanh số, xu hướng và mùa vụ tuần của từng mặt hàng. Đây là mô hình **chuỗi thời gian**, không yêu cầu bảng 13 feature như LightGBM.

## Cách hoạt động

Nhóm sử dụng `statsmodels.tsa.holtwinters.ExponentialSmoothing` với:

- **Level (mức nền):** doanh số bình thường của chuỗi.
- **Trend (xu hướng):** doanh số đang tăng hay giảm.
- **Seasonal (mùa vụ):** mẫu lặp theo **7 ngày trong tuần**.

Cấu hình trong code: `trend="add"`, `seasonal="add"`, `seasonal_periods=7`, `initialization_method="estimated"` và `.fit(optimized=True, use_brute=False)`.

**Dự báo h ngày** trong `ETSState.forecast()` có dạng:

`forecast(h) = max(0, level + h × trend + seasonal_for_h)`, với `h = 1..7`.

### Luồng xử lý đúng theo code

1. `data_access.load_splits(include_test=False)` lấy Train và Validation.
2. `_validate_daily()` kiểm tra ngày liên tiếp, trùng khóa, thiếu dữ liệu, sales âm.
3. Với **mỗi (store,item)**, `fit_item_ets()` học tham số và trạng thái ETS **chỉ trên Train**.
4. `ETSState` lưu `level`, `trend`, 7 `seasonal` states và ba hệ số làm trơn (`alpha`, `beta`, `gamma`).
5. Khi rolling origin tiến sang ngày tiếp theo, `ETSState.update(sale)` **chỉ cập nhật bằng doanh số đã xảy ra đến origin**; không fit lại ETS ở từng origin.
6. `ETSState.forecast(7)` dự báo tương lai từ trạng thái hiện có, không đọc `target_sales` của các ngày đích.
7. `standardize_prediction_long()`, `align_to_reference()` và `evaluate_long()` của B xác nhận đủ 37.380 khóa dự báo và tính MAE/WAPE.
8. `run_ets()` xuất dự báo và bảng tham số từng item.

## Tham số quan trọng

| Tham số / thành phần | Ý nghĩa |
|---|---|
| `seasonal_periods = 7` | Một chu kỳ mùa vụ = 7 ngày |
| `trend = "add"` | Thành phần xu hướng được cộng vào mức nền |
| `seasonal = "add"` | Dao động theo ngày trong tuần được cộng vào mức nền |
| `alpha` (`smoothing_level`) | Trọng số làm trơn level; được `statsmodels` ước lượng từ Train |
| `beta` (`smoothing_trend`) | Trọng số làm trơn trend; được ước lượng từ Train |
| `gamma` (`smoothing_seasonal`) | Trọng số làm trơn mùa vụ; được ước lượng từ Train |
| `horizon = 1..7` | Số ngày tương lai muốn dự báo |

**Không gán alpha/beta/gamma một giá trị cố định**: mã nguồn nhận chúng từ `fitted.params` cho mỗi item.

## Dữ liệu và đặc trưng dùng

- **Input** cho mỗi ETS: chuỗi `sales` liên tiếp theo `date` cho một cặp `(store, item)`.
- Train: **2013-01-01 → 2016-12-31**; Validation: **2017-01-01 → 2017-09-30**.
- Nhóm fit **20 ETS models**, mỗi model một mặt hàng của Store 1; cần ít nhất 14 ngày để khởi tạo mùa vụ tuần (theo `fit_item_ets()`).
- Ở mỗi origin, đầu ra gồm 7 giá trị `predicted_sales`. Cùng **267 origins × 20 items × 7 ngày = 37.380 dự báo** với B/LightGBM.
- Trong rolling Validation, giá trị ngày trước đã diễn ra có thể dùng để cập nhật trạng thái; **không dùng số bán sau `origin_date`**.

## Kết quả

Kết quả thực tế chạy trên máy nhóm:

| Model | MAE ↓ | WAPE ↓ | Hạng trong 4 mô hình |
|---|---:|---:|---:|
| **ETS** | **6.554002** | **11.622804%** | **2** |

ETS **tốt hơn** Seasonal Naive (WAPE 15.110775%) và Last Value (20.670150%), nhưng **kém hơn LightGBM** (10.775348%) trên Validation. Vì vậy nhóm chọn LightGBM cho C5/C6, giữ ETS làm mô hình đối chứng. Chi tiết: [`ROLE_C_VALIDATION_RESULTS.md`](../ROLE_C_VALIDATION_RESULTS.md).

## Lệnh chạy và kiểm thử

```powershell
python -m smartstock.scripts.training --model ets --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
python -m pytest tests/test_role_c_ets.py -q
```

Đầu ra: `smartstock/data/processed/role_c_ets_predictions.csv` (schema chung với B) và `role_c_ets_train_params.csv` (alpha, beta, gamma theo item). So sánh đủ bốn phương pháp bằng `compare_models.py`.

## Hạn chế

- Mô hình chủ yếu dựa trên mức nền, xu hướng và mùa vụ 7 ngày; không trực tiếp học nhiều đặc trưng lịch sử/lịch như LightGBM.
- Mùa vụ được giả định có tính lặp; thay đổi đột ngột, khuyến mãi hoặc ngoại lệ khó phản ánh nếu không có biến bổ sung.
- Cần chuỗi lịch sử liên tục; dữ liệu thiếu/trùng ngày bị từ chối.
- Đây là kết quả **Validation**, chưa phải đánh giá Test cuối cùng.

**Khi cô hỏi:** *ETS khác LightGBM?* → ETS mô hình hóa trạng thái chuỗi theo thời gian cho từng item; LightGBM học quan hệ từ **13 feature** trên nhiều item bằng boosting cây quyết định.

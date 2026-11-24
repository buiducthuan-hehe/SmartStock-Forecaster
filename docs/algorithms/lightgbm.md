# LightGBM — Mô hình dự báo doanh số 7 ngày

> **Phụ trách:** C — Forecasting Models
> **Code thực tế:** [`lightgbm_model.py`](../../smartstock/model/algorithms/lightgbm_model.py), [`features.py`](../../smartstock/model/features.py), [`model_registry.py`](../../smartstock/model/model_registry.py), [`forecast_service.py`](../../smartstock/model/forecast_service.py).
> **Trạng thái:** Đã huấn luyện, đánh giá trên Validation, lưu mô hình và tạo dự báo demo.

## Mục tiêu

Dự báo **số lượng bán (sales) của từng ngày trong 7 ngày tiếp theo** cho Store 1, Item 1–20. Đây là bài toán **Supervised Learning — Regression**: dự đoán giá trị số, không phải phân loại.

## Cách hoạt động

LightGBM là mô hình **Gradient Boosting Decision Trees**: huấn luyện nhiều cây quyết định tuần tự; mỗi cây sau giúp giảm sai số còn lại. Nhóm dùng `lightgbm.LGBMRegressor`, **không tự viết LightGBM from scratch**.

### Luồng dữ liệu đúng theo code

1. `data_access.load_splits(include_test=False)` đọc Train/Validation (hoặc tái tạo đúng các split từ Kaggle).
2. `fit_lightgbm(train)` tạo **rolling-origin training grid** bằng `make_rolling_origin_frame()`; mỗi origin có 7 nhãn tương ứng với 7 horizon.
3. `make_origin_features()` và `make_model_frame()` tạo **X** từ lịch sử đến origin và đặc trưng lịch. **y** là `target_sales` ở ngày đích, chỉ dùng trong pha training.
4. `LGBMRegressor(...).fit(X, y)` học quy luật doanh số.
5. `train_and_predict()` tạo X Validation từ lịch sử chỉ đến **mỗi** `origin_date`, dự báo với `model.predict()`, chặn dự báo âm bằng `np.clip(..., 0, None)`.
6. `standardize_prediction_long()`, `align_to_reference()` và `evaluate_long()` của B kiểm tra đúng khóa và tính MAE/WAPE trên 37.380 dự báo.
7. Sau khi chọn mô hình bằng Validation, `save_model.py` huấn luyện lại trên Train + Validation và `model_registry.py` lưu `.joblib` kèm metadata `.json`; `forecast_service.predict_7days()` nạp mô hình đã lưu để dự báo.

## Tham số quan trọng

Thông số **được đặt trực tiếp trong** `fit_lightgbm()`:

| Parameter | Giá trị | Tác dụng |
|---|---:|---|
| `objective` | `regression` | Dự đoán doanh số dạng số liên tục |
| `n_estimators` | `180` | Số cây boosting |
| `learning_rate` | `0.05` | Mức đóng góp của mỗi cây |
| `num_leaves` | `31` | Độ phức tạp tối đa theo số lá của mỗi cây |
| `min_child_samples` | `20` | Số mẫu tối thiểu ở lá để giảm khớp quá mức |
| `random_state` | `42` | Giúp kết quả lặp lại ổn định hơn |
| `n_jobs` | `2` | Số luồng xử lý |
| `horizon` | `1..7` | Mô hình dự đoán trực tiếp theo từng khoảng ngày |

Lưu ý: đây là cấu hình nhóm đang sử dụng; **không khẳng định đã tối ưu siêu tham số** qua tìm kiếm toàn diện.

## Dữ liệu và đặc trưng dùng

**X có 13 feature**, định nghĩa tại `MODEL_FEATURES` trong `smartstock/model/features.py`:

| Nhóm | Các cột |
|---|---|
| Khóa và khoảng dự báo | `store`, `item`, `horizon` |
| Thời gian | `origin_day_of_week`, `target_day_of_week`, `target_month`, `target_day_of_year` |
| Doanh số quá khứ | `lag_1`, `lag_7`, `lag_14`, `lag_28` |
| Bình quân quá khứ | `rolling_mean_7`, `rolling_mean_28` |

**Quy ước đặc biệt trong code:** `lag_1 = sales(origin_date)`; `lag_7 = sales(origin_date - 6 ngày)`, do lag tính theo **ngày dự báo đầu tiên**, không phải lùi đúng 7 ngày từ origin. Các rolling mean bao gồm ngày origin và các ngày trước đó. Cần ít nhất **28 ngày lịch sử** để có đủ đặc trưng.

**y (label):** `target_sales` trong tập Train. Cột `target_sales`/`actual_sales` **không nằm trong X**. Với Validation, nhãn thật chỉ dùng tính metrics sau khi đã dự báo.

- Train: 2013–2016; **199.780 mẫu train** sau khi tạo rolling-origin/horizon.
- Validation: 2017-01-01 → 2017-09-30; **37.380 mẫu**, cùng bộ khóa với B.
- Test (2017-10-01 → 2017-12-31) không dùng để chọn hay huấn luyện mô hình.

## Kết quả

Kết quả thật nhóm chạy trên **Validation trước khi refit**:

| Model | MAE ↓ | WAPE ↓ | Hạng trong 4 mô hình |
|---|---:|---:|---:|
| **LightGBM** | **6.076129** | **10.775348%** | **1** |

So với Seasonal Naive (WAPE 15.110775%) và ETS (11.622804%), LightGBM có WAPE thấp hơn trên cùng **37.380** dự báo. Bảng đầy đủ: [`ROLE_C_VALIDATION_RESULTS.md`](../ROLE_C_VALIDATION_RESULTS.md).

**Lưu và suy luận:** Sau khi khóa lựa chọn, C5 refit trên Train + Validation đến **2017-09-30**, tạo **238.000 mẫu train** và lưu bản `lightgbm_v1`. C6 dùng bản lưu này để xuất **140 dự báo** (20 items × 7 ngày, 2017-10-01 → 2017-10-07). WAPE trên Validation **không phải** điểm số Test của bản refit.

## Lệnh chạy và kiểm thử

```powershell
# C2: đánh giá trên Validation
python -m smartstock.scripts.training --model lightgbm --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"

# C5: chọn/lưu mô hình sau khi đã có benchmark của đủ 4 mô hình
python -m smartstock.scripts.save_model --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"

# C6: dự báo từ mô hình đã lưu
python -m smartstock.scripts.forecast --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"

python -m pytest tests/test_role_c_lightgbm.py tests/test_role_c_model_registry.py tests/test_role_c_forecast.py -q
```

**Đầu ra:** `role_c_lightgbm_predictions.csv`, `saved_models/lightgbm_v1.joblib` và `.json` (chỉ trên máy), `role_c_forecast_7d.csv` và `.json` cho D/E. **Không push dữ liệu hoặc file model lên GitHub.**

## Hạn chế

- Độ chính xác hiện báo cáo là **Validation**, chưa chứng minh hiệu quả trên Test cuối cùng hoặc dữ liệu thực tế sau 2017.
- Phụ thuộc lịch sử doanh số đủ ngày, đúng schema; không có biến giá bán, khuyến mãi, ngày lễ, tồn kho thực tế.
- Mô hình dự báo ra số thực; việc làm tròn thành lượng đặt hàng thuộc module D/E.
- Bản model C5 được khóa tại `trained_through=2017-09-30`; muốn dự báo ngày mới phải có dữ liệu mới và lưu phiên bản model mới.

**Khi cô hỏi:** *Input/Output?* → **X** gồm 13 đặc trưng, **y** là sales khi huấn luyện; khi inference nhận lịch sử đến origin, trả về **7 số dự báo cho mỗi item**.

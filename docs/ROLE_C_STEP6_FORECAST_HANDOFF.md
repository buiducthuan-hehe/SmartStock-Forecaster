# ROLE C — C6: DỰ BÁO 7 NGÀY VÀ BÀN GIAO D/E

## 1. Mục tiêu

C6 **nạp mô hình LightGBM C5 đã lưu**, dự báo **7 ngày tiếp theo** cho Store 1 và Item 1–20, và cung cấp output thống nhất để D (mô phỏng tồn kho) và E (API/ledger) dùng lại.

**Không đào tạo lại mô hình tại inference; không sửa `data_access.py`, `evaluation.py`, `compare_models.py` của B.**

Luồng xử lý:

```text
A: Train/Validation (hoặc B tái tạo split từ Kaggle)
                    │
                    ▼
     smartstock/scripts/forecast.py
                    │
          load_splits(Test=False)
                    ▼
       smartstock/model/forecast_service.py
                    │
        load_model_bundle() C5
                    │
      make_model_frame() (features.py)
                    │
          predict_7days()
                    ▼
          140 dự báo: 20 items × 7 days
                    │
            ┌───────┴─────────┐
            ▼                 ▼
     CSV cho D          JSON cho E/API
```

## 2. Các file (theo kiến trúc dự án)

| File | Mục đích |
|---|---|
| `smartstock/model/forecast_service.py` | Hàm **`predict_7days()`**, interface gọi từ code D/E, sinh đúng 7 ngày mỗi mặt hàng |
| `smartstock/scripts/forecast.py` | CLI chạy inference và xuất file CSV/JSON, không có logic huấn luyện |
| `tests/test_role_c_forecast.py` | 10 test: schema, lịch dự báo, subset item, không rò rỉ Test, lưu file |
| `docs/ROLE_C_STEP6_FORECAST_HANDOFF.md` | Hợp đồng dữ liệu và hướng dẫn chạy/bàn giao |

**Giữ nguyên:** LightGBM, ETS, `features.py`, `model_registry.py`, `training.py`, `save_model.py`, code của A/B.

## 3. Trước khi chạy

- Thao tác tại **thư mục gốc** `SmartStock-Forecaster` và đúng nhánh `feature/c-forecast-models`.
- C5 phải chạy thành công, tạo **trên máy của bạn**:
  - `smartstock/model/saved_models/lightgbm_v1.joblib`
  - `smartstock/model/saved_models/lightgbm_v1.json`
- Có một trong hai nguồn:
  - File Role A tại `smartstock/data/processed/` (Train/Validation/Val Features), hoặc
  - Kaggle `train.csv` tại `$HOME\Downloads\demand-forecasting-kernels-only\train.csv`.
- Các file `.joblib`, `.json` sinh trong `saved_models`, CSV/JSON sinh trong `processed` đều **không đưa lên Git**.
- **Chỉ nạp joblib do mình tự tạo từ nguồn đáng tin cậy**; không mở file model lạ gửi qua mạng.

## 4. Chạy thử trên Windows (PowerShell)

Kiểm tra model C5:

```powershell
Test-Path .\smartstock\model\saved_models\lightgbm_v1.joblib
Test-Path .\smartstock\model\saved_models\lightgbm_v1.json
```

Chạy test C6 rồi chạy toàn bộ repository:

```powershell
python -m pytest tests/test_role_c_forecast.py -q
python -m pytest -q
```

Nếu đang dùng Kaggle:

```powershell
python -m smartstock.scripts.forecast --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
```

Hoặc khi đã có file A trên máy:

```powershell
python -m smartstock.scripts.forecast --source role_a
```

Kết quả mong đợi với model C5 đã huấn luyện tới 2017-09-30:

```text
C6 PASSED | Model: lightgbm_v1 | Items: 20 | Forecasts: 140 | Origin: 2017-09-30
...
CSV for D/E: ...\smartstock\data\processed\role_c_forecast_7d.csv
JSON for API: ...\smartstock\data\processed\role_c_forecast_7d.json
```

Thử riêng Item 1/2/3 (nếu D/E chỉ muốn xem nhanh):

```powershell
python -m smartstock.scripts.forecast --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv" --items 1,2,3
```

**Lưu ý:** chạy với `--items` sẽ **ghi đè CSV/JSON trước đó** bằng kết quả chỉ của các item đã chọn; để lấy lại 140 dòng hãy chạy lệnh không có `--items`.

## 5. Hợp đồng đầu ra bàn giao D/E

`smartstock/data/processed/role_c_forecast_7d.csv` (bảy cột):

| Trường | Kiểu | Giải thích |
|---|---|---|
| `store` | int | Cửa hàng (demo Store 1) |
| `item_id` | int | Mã mặt hàng 1–20 |
| `origin_date` | YYYY-MM-DD | Ngày cuối cùng được quan sát doanh số |
| `forecast_date` | YYYY-MM-DD | Ngày bán hàng cần dự báo |
| `horizon` | int | 1,2,...,7 |
| `predicted_sales` | float | Nhu cầu dự kiến, không âm, có thể là số thập phân |
| `model_name` | str | `LightGBM` |

**Khóa định danh:** `(store, item_id, origin_date, forecast_date, horizon)`. Không có `target_sales`, `actual_sales`, `stock`, `lead_time` trong output của C; dữ liệu tồn kho thuộc trách nhiệm D/E.

JSON `role_c_forecast_7d.json` có các trường `schema_version`, `model_version`, `trained_through`, `origin_date`, `horizon_days`, `n_items`, `n_predictions`, `prediction_columns`, `predictions` (mảng bản ghi cùng 7 trường CSV).

**D lưu ý:** `predicted_sales` là ước lượng liên tục; khi mô phỏng đơn hàng phải chọn rõ chính sách làm tròn và xử lý tồn kho. **E lưu ý:** khi trả API có thể dùng JSON trên, hoặc gọi hàm `predict_7days()` trong Python. Không lấy các số dự báo làm số hàng tồn thực tế.

## 6. Cách dùng trong Python (không chạy train lại)

```python
import pandas as pd
from smartstock.model.algorithms.data_access import load_splits
from smartstock.model.forecast_service import predict_7days

splits = load_splits(source="kaggle", kaggle_train=r"C:\path\to\train.csv", include_test=False)
history = pd.concat([splits.train, splits.val], ignore_index=True)
forecast = predict_7days(history)  # 140 dòng: 20 items × 7 ngày
print(forecast.head())
```

Có thể dùng `predict_7days(history, store_id=1, item_ids=[1])` để lấy bảy dòng của Item 1. Chỉ cần model C5 đã lưu ở `saved_models`.

## 7. Quy tắc chống rò rỉ dữ liệu và giới hạn demo

1. Model `lightgbm_v1` huấn luyện đến **2017-09-30** trên Train+Validation, không huấn luyện bằng Test.
2. Hàm C6 **khóa `origin_date` bằng `trained_through` trong metadata**. Nếu muốn forecast từ ngày khác, cần có dữ liệu thực tế mới và phiên bản model mới, không tự gán ngày hiện tại.
3. Dự báo là cho **01/10/2017 đến 07/10/2017**; đây là demo trên dữ liệu lịch sử, **không phải** doanh số dự báo năm 2026.
4. Nếu history chứa dữ liệu tương lai của một item sau origin, C6 **báo lỗi**; không lấy dữ liệu Test làm feature.
5. C6 không tính MAE/WAPE Test và **không mở tập Test** ở bước này.
6. C6 không làm tròn giá trị `predicted_sales` để D/E có thể tự thiết kế chính sách quy đổi nhu cầu ra số lượng đặt hàng.

## 8. Git (chỉ khi test và chạy thật đạt)

```powershell
git branch --show-current
git status --short
git add smartstock/model/forecast_service.py smartstock/scripts/forecast.py tests/test_role_c_forecast.py docs/ROLE_C_STEP6_FORECAST_HANDOFF.md
git diff --cached --name-only
git diff --cached --check
git commit -m "feat(forecast): add 7-day inference contract for inventory modules"
git push -u origin HEAD
```

**Không commit** `train.csv`, `role_c_forecast_7d.csv`, `role_c_forecast_7d.json`, `.joblib` hoặc model metadata.

## 9. Phạm vi còn lại C7

- Chạy toàn bộ kiểm thử; kiểm tra `git status` và tài liệu C1–C6.
- Đồng bộ interface JSON/CSV với thành viên D/E/F.
- Rà soát các file khung và README để người khác biết chạy đúng lệnh.
- Tạo Pull Request từ `feature/c-forecast-models` vào `main` **sau khi review**; chưa tự merge.

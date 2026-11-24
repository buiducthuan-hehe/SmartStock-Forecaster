# ROLE C — KIỂM TRA CUỐI & BÀN GIAO DỰ BÁO SMARTSTOCK

> Đồ án: SmartStock-Forecaster · Vai trò C: Forecasting Models  
> Nhánh: `feature/c-forecast-models` · Commit C6 đã push: `9d2d67a`  
> Trạng thái: C2–C6 đã chạy thành công trên máy thành viên C; C7 cần xác nhận trên máy và mở PR để nhóm review.

## 1. Tóm tắt cho nhóm (không nhầm Validation và Test)

**Bài toán:** dự báo số lượng bán mỗi ngày cho **Store 1, Item 1–20**, trong **7 ngày tới**.

- A: cung cấp dữ liệu được làm sạch/chia theo thời gian (hoặc B tái tạo đúng split từ Kaggle).
- B: định nghĩa tập dự báo chung 267 mốc × 20 item × 7 horizon = **37.380 dự báo Validation**; tính MAE/WAPE và so sánh.
- C: LightGBM và ETS, chọn LightGBM trên Validation, huấn luyện lại tới **30/09/2017**, lưu version `lightgbm_v1`; tạo **140 dự báo** cho **01–07/10/2017**, không sử dụng nhãn Test.
- D: tiêu thụ `predicted_sales` để mô phỏng chính sách tồn kho (tồn kho/lead time là giả định mô phỏng riêng).
- E: tiêu thụ đầu ra JSON/hàm Python để tích hợp backend/API và sổ kho; không coi `predicted_sales` là `stock`.
- F: đưa kết quả lên dashboard và báo cáo; ghi rõ đây là demo trên **dữ liệu lịch sử 2017**, không phải dự báo ngày hiện tại 2026.

**Kết quả Validation thực tế từ máy thành viên C:**

| Thứ hạng | Model | MAE (càng thấp càng tốt) | WAPE (càng thấp càng tốt) |
|---|---|---:|---:|
| 1 | **LightGBM** | **6.076129** | **10.775348%** |
| 2 | ETS | 6.554002 | 11.622804% |
| 3 | Seasonal_Naive | 8.520840 | 15.110775% |
| 4 | Last_Value | 11.655725 | 20.670150% |

Các mô hình được so trên cùng 37.380 dòng Validation. **Chưa báo cáo điểm Test**; mô hình đã được chọn bằng Validation nên tuyệt đối không dùng Test để tiếp tục chọn/tinh chỉnh.

## 2. Kiến trúc thống nhất (không nhân đôi code A/B)

```text
smartstock/
  data/                                 # A: dữ liệu
  model/
    features.py                         # C: feature tại origin, chống leakage
    model_registry.py                   # C: lưu/nạp model có version
    forecast_service.py                # C: predict_7days(history)
    algorithms/
      data_access.py                    # B: loader A/Kaggle
      baselines.py                      # B: Last Value / Seasonal Naive
      evaluation.py                     # B: MAE/WAPE, contract
      compare_models.py                 # B: benchmark chung
      final_test.py                     # B: Test cuối theo quy trình nhóm
      lightgbm_model.py                 # C: train + validation LightGBM
      ets_model.py                      # C: train + validation ETS
    saved_models/                       # C: model nhị phân + metadata cục bộ, KHÔNG lên Git
  scripts/
    training.py                         # C: CLI LightGBM/ETS
    save_model.py                       # C: chọn champion + refit Train+Val
    forecast.py                         # C: CLI tạo CSV/JSON cho D/E
    verify_role_c.py                    # C7: KIỂM TRA READ-ONLY output/metadata

tests/test_role_c_*.py                  # Unit/integration test của C

docs/ROLE_C_*.md                       # Tài liệu triển khai, kết quả và bàn giao
```

**Không sửa lại** `data_access.py`, `evaluation.py`, `compare_models.py` chỉ để phục vụ C. Tái sử dụng các hàm của B. Giữ các file CSV, JSON sinh ra ở `smartstock/data/processed/`.

## 3. D/E/F clone repo mới: cách tái tạo từ đầu

> Tất cả lệnh chạy ở **gốc project**, trong `.venv` đã kích hoạt. Cần **file Kaggle `train.csv` trên máy riêng**, không có trong repo vì Git ignore. Nếu quy trình A cung cấp đủ `train_2013_2016.csv`, `val_2017_01_09.csv`, `val_features_7d.csv`, có thể thay `--source kaggle --kaggle-train ...` bằng `--source role_a`.

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
```

**Bước 1.** Tạo lại hai file dự báo Validation (C2/C3):

```powershell
$kaggle = "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
Test-Path $kaggle
python -m smartstock.scripts.training --model lightgbm --source kaggle --kaggle-train $kaggle
python -m smartstock.scripts.training --model ets --source kaggle --kaggle-train $kaggle
```

**Bước 2.** Tính benchmark chung của B (4 model):

```powershell
python -m smartstock.model.algorithms.compare_models --source kaggle --kaggle-train $kaggle --predictions smartstock/data/processed/role_c_lightgbm_predictions.csv --predictions smartstock/data/processed/role_c_ets_predictions.csv
```

**Bước 3.** Lưu model đã chọn trên chính máy đó (C5):

```powershell
python -m smartstock.scripts.save_model --source kaggle --kaggle-train $kaggle
```

Bước này tạo **`smartstock/model/saved_models/lightgbm_v1.joblib` và `.json` trên máy**. Artifact này **không đi theo Git clone**; không tải/nạp các file pickle/joblib không đáng tin cậy.

**Bước 4.** Dự báo 7 ngày cho D/E (C6):

```powershell
python -m smartstock.scripts.forecast --source kaggle --kaggle-train $kaggle
```

**Bước 5.** Chạy kiểm tra bàn giao C7 (chỉ đọc, không train lại, không mở Test):

```powershell
python -m smartstock.scripts.verify_role_c
```

Kết quả mặc định cần thấy:

```text
C7 PASSED | Model: lightgbm_v1 | Items: 20 | Forecasts: 140 | Origin: 2017-09-30
CSV/JSON contract: OK | No Test data read
```

Lưu ý: Nếu ai đó chạy C6 với `--items 1,2,3` thì CSV/JSON bị ghi đè thành **21 dòng**; kiểm tra C7 vẫn chấp nhận tập con hợp lệ. Để quay về 140 dòng, chạy lại C6 không có `--items`.

## 4. Giao diện chính thức D/E sử dụng

CSV cục bộ: `smartstock/data/processed/role_c_forecast_7d.csv`. Các cột **đúng thứ tự**:

| Tên | Kiểu | Ý nghĩa |
|---|---|---|
| `store` | integer | ID cửa hàng (demo = 1) |
| `item_id` | integer | Mặt hàng 1–20 |
| `origin_date` | YYYY-MM-DD | Ngày cuối cùng đã biết nhu cầu |
| `forecast_date` | YYYY-MM-DD | Ngày được dự báo |
| `horizon` | 1–7 | Số ngày tính từ origin |
| `predicted_sales` | float >= 0 | Nhu cầu dự báo, không nhất thiết là số nguyên |
| `model_name` | string | `LightGBM` |

Khóa duy nhất: `(store, item_id, origin_date, forecast_date, horizon)`. Mỗi item có đúng 7 ngày, tổng 140 dòng cho phạm vi mặc định. **Không có `actual_sales`, `target_sales` hoặc số liệu tồn kho thật trong output C**.

JSON: `smartstock/data/processed/role_c_forecast_7d.json`. Đây là **object wrapper**, không phải mảng JSON thuần; E/F lấy `payload["predictions"]`. Header còn có `schema_version`, `model_version`, `origin_date`, `trained_through`, `horizon_days`, `n_items`, `n_predictions`, `prediction_columns`.

Ví dụ dùng trực tiếp trong Python:

```python
import pandas as pd
from smartstock.model.algorithms.data_access import load_splits
from smartstock.model.forecast_service import predict_7days

splits = load_splits(source="kaggle", kaggle_train=r"C:\path\to\train.csv", include_test=False)
history = pd.concat([splits.train, splits.val], ignore_index=True)
forecast_df = predict_7days(history, store_id=1, item_ids=[1, 2, 3])
# 3 items x 7 days = 21 rows; model C5 must have been generated locally
```

**D:** `predicted_sales` là số thực không âm; nếu chính sách cần số sản phẩm nguyên thì chọn và ghi rõ quy tắc `ceil`/`round` phía D, không sửa đầu ra dự báo của C. Tồn kho đầu kỳ, lead time, safety stock là tham số mô phỏng do D/E quản lý.

**E:** nếu tạo endpoint, giữ nguyên tên cột/JSON field; backend có thể load JSON đã xuất hoặc gọi Python service. Không được quảng cáo model `lightgbm_v1` là dự báo từ ngày hiện tại.

**F:** trên UI ghi “Dự báo minh họa: 01–07/10/2017”, “LightGBM (Validation WAPE 10.78%)”; không trình bày WAPE Validation như số Test.

## 5. QA cuối của C

Đã xác nhận trên máy thành viên C, sau C6:

- `python -m pytest -q`: **68 passed, 1 skipped**; 142 cảnh báo Pandas deprecation (không phải lỗi test).
- `python -m smartstock.scripts.forecast ...`: **C6 PASSED** với 140 dòng; đúng 7 ngày × 20 item; dự báo Item 1/01–07/10/2017.
- Commit `9d2d67a` đã push lên nhánh `feature/c-forecast-models`.

Ở môi trường kiểm tra C7, **8/8 test mới** và **45/45 test phần C** đạt; lệnh `verify_role_c` xác nhận CSV/JSON 140 dòng cùng metadata, không load joblib để kiểm tra. Thành viên C phải chạy lại trên Windows sau khi copy C7.

**Giới hạn kiểm tra C7:** script kiểm tra sự nhất quán của file CSV/JSON và metadata, **không chứng minh MAE Test, không kiểm chứng model binary nội dung**, không kiểm tra tồn kho thật và không thay thế test tích hợp hệ thống D/E/F.

## 6. Git hygiene trước khi PR

Chạy tại gốc repository:

```powershell
git branch --show-current
git status --short
git diff --check
git diff --cached --check
git diff --cached --name-only

git check-ignore smartstock/model/saved_models/lightgbm_v1.joblib
# Kiểm tra JSON metadata của model có được ignore không
git check-ignore smartstock/model/saved_models/lightgbm_v1.json
# Kiểm tra CSV/JSON dự báo có được ignore không
git check-ignore smartstock/data/processed/role_c_forecast_7d.csv
git check-ignore smartstock/data/processed/role_c_forecast_7d.json
```

Lệnh `git check-ignore` **chỉ in đường dẫn khi file được ignore**; nếu không có kết quả, kiểm tra `.gitignore` trước khi push. Không dùng `git add -f` với dữ liệu Kaggle, artifact `.joblib` hoặc JSON output.

Sau C7, chỉ stage ba file: `smartstock/scripts/verify_role_c.py`, `tests/test_role_c_handoff.py`, `docs/ROLE_C_FINAL_HANDOFF.md`. Sau đó tạo PR từ nhánh C vào `main` và **đợi review/checks**, không tự động merge.

## 7. Mẫu nội dung PR GitHub

**Title:** `feat(model): complete Role C forecasting and D/E handoff`

**Description:**

```markdown
## Mục tiêu
Hoàn thiện C1–C7: LightGBM, ETS, đánh giá chung với B, chọn mô hình, lưu/nạp model và dự báo 7 ngày cho D/E.

## Kết quả Validation
- 37.380 dự báo chung, Store 1, Item 1–20, 7 ngày.
- LightGBM: MAE 6.076129, WAPE 10.775348% (tốt nhất).
- ETS: MAE 6.554002, WAPE 11.622804%.
- Seasonal_Naive: MAE 8.520840, WAPE 15.110775%.
- Last_Value: MAE 11.655725, WAPE 20.670150%.

## Hợp đồng bàn giao
- `smartstock.model.forecast_service.predict_7days(history)`
- CSV `role_c_forecast_7d.csv` + JSON `role_c_forecast_7d.json` (local, không commit)
- `python -m smartstock.scripts.verify_role_c`
- Tài liệu: `docs/ROLE_C_FINAL_HANDOFF.md`

## Đảm bảo
- Không truy cập nhãn Test để huấn luyện hoặc tinh chỉnh.
- Khóa origin theo metadata trained_through (2017-09-30).
- Không commit model binary, dữ liệu Kaggle, forecast output.
- Đề nghị A/B/D/E/F review hợp đồng trước khi merge.
```

## 8. Checklist phối hợp trước khi merge

- [ ] C chạy test toàn repo và `verify_role_c` sau khi copy file C7.
- [ ] C xác nhận các file dữ liệu và model đã được Git ignore, `git status` không có thay đổi lạ.
- [ ] B xác nhận benchmark 37.380 dòng trên Validation và quy trình Test cuối.
- [ ] D nhận schema CSV, định nghĩa cách làm tròn và giả định tồn kho.
- [ ] E nhận wrapper JSON/`predictions` và import `predict_7days` chính xác.
- [ ] F nhận bảng MAE/WAPE và chú thích demo lịch sử 2017.
- [ ] Reviewer xác nhận nhánh C cập nhật `main` nếu có thay đổi từ đồng đội, checks pass, không conflict.
- [ ] Chỉ merge sau khi review; giữ Test cuối như quy định nhóm.

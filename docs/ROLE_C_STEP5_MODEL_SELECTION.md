# ROLE C – BƯỚC C5: CHỌN VÀ LƯU MÔ HÌNH TỐT NHẤT

## 1. Mục đích

- Chọn một mô hình dự báo trên **Validation**, không chọn theo Test.
- Kiểm chứng benchmark của B/C sử dụng **cùng 37.380 dự báo** và fingerprint nguồn.
- **Giữ nguyên các tham số LightGBM đã được đánh giá**: `n_estimators=180`, `learning_rate=0.05`, `num_leaves=31`, `min_child_samples=20`, `random_state=42`.
- Sau khi chọn, huấn luyện lại LightGBM bằng **Train + Validation** (từ 2013-01-01 đến 2017-09-30) và lưu ra `saved_models`.
- Không đọc các nhãn Test (2017-10-01 đến 2017-12-31), không lấy điểm Test để chỉnh mô hình.

## 2. Cấu trúc code

| File | Trách nhiệm |
|---|---|
| `smartstock/model/algorithms/lightgbm_model.py` | Dùng chung `fit_lightgbm()` cho C2 và C5; C2 vẫn dùng `train_and_predict()` |
| `smartstock/model/features.py` | Tạo X, feature lag/rolling tại origin (giữ nguyên) |
| `smartstock/model/model_registry.py` | Đọc benchmark, kiểm tra fingerprint, chọn model, lưu và nạp model `.joblib` + `.json` |
| `smartstock/scripts/save_model.py` | Entrypoint C5, không làm lại code B |
| `smartstock/model/saved_models/.gitignore` | Không push model và metadata được sinh ra |
| `tests/test_role_c_model_registry.py` | Kiểm thử chọn model, fingerprint, Test lock, lưu/nạp, schema |

Không thay đổi `baselines.py`, `evaluation.py`, `compare_models.py` hoặc code ETS.

## 3. Dữ liệu và lựa chọn mô hình

### Kết quả từ Terminal của thành viên C (Validation, không phải Test)

| Mô hình | MAE | WAPE (%) |
|---|---:|---:|
| **LightGBM** | **6.076129** | **10.775348** |
| ETS | 6.554002 | 11.622804 |
| Seasonal Naive | 8.520840 | 15.110775 |
| Last Value | 11.655725 | 20.670150 |

Chọn **LightGBM** vì **WAPE Validation thấp nhất**, sau đó huấn luyện lại trên Train+Validation. Lưu ý **MAE/WAPE trên bảng là của C2 trước khi huấn luyện lại**, không phải đánh giá của model huấn luyện lại.

`get_validation_selection()` đọc hai file đã được `compare_models.py` tạo:

- `smartstock/data/processed/benchmark_metrics_overall.csv`
- `smartstock/data/processed/benchmark_contract.json`

Nó từ chối khi thiếu mô hình, sai lượng mẫu, fingerprint khác, hoặc LightGBM không phải mô hình đứng đầu. Không tự ghi cứng kết quả Validation vào code.

## 4. Chạy ở thư mục gốc repository (Windows PowerShell)

### Cài dependencies (nếu cần)

```powershell
python -m pip install -r requirements.txt
```

### Nếu chưa có hai file benchmark

```powershell
python -m smartstock.model.algorithms.compare_models --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv" --predictions "smartstock/data/processed/role_c_lightgbm_predictions.csv" --predictions "smartstock/data/processed/role_c_ets_predictions.csv"
```

### Kiểm thử C5 và toàn bộ repo

```powershell
python -m pytest tests/test_role_c_model_registry.py -q
python -m pytest -q
```

### Chọn và lưu LightGBM

```powershell
python -m smartstock.scripts.save_model --source kaggle --kaggle-train "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
```

Kết quả mong đợi (số liệu từ bộ dữ liệu Store 1, Item 1–20):

```text
C5 PASSED | Selected: LightGBM | Refit samples: 238000
Validation WAPE before refit: 10.775348%
Training data through: 2017-09-30 (NO TEST)
Saved model: ...\smartstock\model\saved_models\lightgbm_v1.joblib
Saved metadata: ...\smartstock\model\saved_models\lightgbm_v1.json
```

- `.joblib`: mô hình LightGBM đã train, dùng cho inference, **không upload lên Git**.
- `.json`: metadata version, đặc trưng, phạm vi dữ liệu, tham số, MAE/WAPE trước khi refit, khóa Validation.
- Sau khi train+val, có 238.000 **mẫu học** (không phải 238.000 ngày dữ liệu).

### Kiểm tra artifact được nạp lại

```powershell
python -c "from smartstock.model.model_registry import load_model_bundle; m, info = load_model_bundle(); print(info['version'], info['trained_through'], info['n_training_examples'], m.n_features_in_)"
```

### Kiểm tra model không bị đưa lên Git

```powershell
git check-ignore -v smartstock/model/saved_models/lightgbm_v1.joblib
git status --short
```

**Không chạy `git add -f` lên các file model `.joblib`/`.json`**, không push Kaggle CSV hoặc benchmark CSV.

## 5. Đầu vào / đầu ra và luồng dữ liệu

1. `data_access.load_splits(include_test=False)`: đọc Train và Validation theo hợp đồng A/B.
2. `get_validation_selection()`: so sánh WAPE và fingerprint của bộ Validation.
3. `fit_lightgbm(train + val)`: huấn luyện lại bằng lịch sử đã quan sát tới 2017-09-30.
4. `save_model_bundle()`: lưu model `.joblib` cùng metadata `.json`.
5. `load_model_bundle()`: nạp lại model; xác nhận schema feature còn khớp.

**Lưu ý về thời gian:** Dữ liệu Kaggle của nhóm kết thúc năm 2017. Model này chỉ minh họa dự báo từ lịch sử được cấp cho hệ thống; để dự báo thực sự cho ngày hiện tại năm 2026, cần có dữ liệu doanh số cập nhật đến origin_date hiện tại.

## 6. Bước C6

C6 sẽ dùng `load_model_bundle()` + `make_model_frame()` để tạo `predict_7days(history)`; output schema chuẩn sẽ có:

```text
store, item_id, origin_date, forecast_date, horizon, predicted_sales, model_name
```

Phần D/E đọc output này để mô phỏng và đề xuất tồn kho. Ở C5 ta mới đảm bảo **model đã lưu và nạp được**, chưa coi C6 là hoàn thành.

## 7. Git

Chỉ stage đúng các file source/test/docs của C5; artifact model đã có `.gitignore` riêng. Sau khi kiểm thử và chạy thành công:

```powershell
git add smartstock/model/algorithms/lightgbm_model.py smartstock/model/model_registry.py smartstock/model/saved_models/.gitignore smartstock/scripts/save_model.py tests/test_role_c_model_registry.py docs/ROLE_C_STEP5_MODEL_SELECTION.md
git diff --cached --name-only
git diff --cached --check
git commit -m "feat(model): select and persist LightGBM champion"
git push -u origin HEAD
```

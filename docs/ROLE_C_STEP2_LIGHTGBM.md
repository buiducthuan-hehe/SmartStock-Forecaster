# C2 – Huấn luyện LightGBM dự báo 7 ngày (SmartStock)

## Trạng thái

Code này dựa trên source thật của Role B (`data_access.py`, `evaluation.py`, `compare_models.py`).
Nó chỉ thay module LightGBM đang là placeholder và thêm test/tài liệu riêng.
**Chưa có số liệu MAE/WAPE trên dữ liệu Kaggle thật ở máy bạn** – các lệnh bên dưới dùng để lấy kết quả đó.

## 1. Chuẩn bị

Chạy trong thư mục gốc repository, trên nhánh `feature/c-forecast-models`:

```powershell
python -m pip install -r requirements.txt
```

## 2. Chạy mô hình

Nếu đủ file A trong `smartstock/data/processed/` (`train_2013_2016.csv`,
`val_2017_01_09.csv`, `val_features_7d.csv`):

```powershell
python -m smartstock.model.algorithms.lightgbm_model --source role_a
```

Nếu có Kaggle `train.csv` nhưng code A chưa merge vào `main`:

```powershell
python -m smartstock.model.algorithms.lightgbm_model --source kaggle --kaggle-train smartstock/data/raw_data/train.csv
```

**Phải truyền `--kaggle-train`** vì hàm tự tìm dữ liệu của B chưa tìm ở `smartstock/data/raw_data/`.
Chỉ dùng `train.csv` của Kaggle có cột `sales`.

## 3. Kiểm thử

```powershell
python -m pytest tests/test_role_c_lightgbm.py -q
python -m pytest -q
```

## 4. Kết quả đầu ra

File `smartstock/data/processed/role_c_lightgbm_predictions.csv` có các cột:

`store,item_id,origin_date,forecast_date,horizon,model_name,predicted_sales`

Dự kiến **37.380 dòng** nếu dùng Store 1, Item 1–20, Validation 01–09/2017.
MAE/WAPE được tính bằng `evaluation.py` chính thức của B.

So sánh 3 mô hình trên cùng mẫu Validation:

```powershell
python -m smartstock.model.algorithms.compare_models --source kaggle --kaggle-train smartstock/data/raw_data/train.csv --predictions smartstock/data/processed/role_c_lightgbm_predictions.csv
```

Nếu đã có đủ file A, dùng `--source role_a` thay cho `--source kaggle --kaggle-train ...`.

## 5. Cách tránh data leakage

- Train chỉ dùng 2013–2016, **không fit trên Validation hoặc Test**.
- Tại `origin_date`, `lag_1` = sales **ngày origin**, `lag_7` = sales origin-6,
  `rolling_mean_7` = doanh số trung bình 7 ngày đến hết origin.
  Mốc tham chiếu là ngày dự báo đầu tiên (`origin_date + 1`).
- Tại các mốc rolling Validation, dùng các sales đã biết **trước hoặc tại origin**,
  không dùng sales ngày tương lai; không dùng `target_sales` làm feature.
- Các feature lịch của ngày cần dự báo (`forecast_date`) biết sẵn tại origin.
- Dự kiến **199.780** mẫu training (1.427 origins × 7 horizon × 20 items),
  và **37.380** lượt Validation (267 origins × 7 horizon × 20 items).
- Các cửa sổ Validation chồng lấn; số lượt dự báo không đồng nghĩa số ngày độc lập.

## 6. Giới hạn và bước tiếp theo

- Hyperparameter LightGBM hiện là cấu hình thử nghiệm C2, **chưa tuning**.
- Chưa xuất model đã lưu; sẽ làm ở C5 sau khi so sánh với baseline và ETS.
- Không khẳng định LightGBM tốt hơn Seasonal Naive trước khi có số liệu.
- Test 10–12/2017 được giữ riêng để đánh giá cuối sau khi chốt mô hình.
- Không commit CSV Kaggle hoặc file dự báo/dữ liệu xử lý.

## 7. Git

```powershell
git status
git add smartstock/model/algorithms/lightgbm_model.py
git add tests/test_role_c_lightgbm.py
git add docs/ROLE_C_STEP2_LIGHTGBM.md
git diff --cached --name-only
git diff --cached --check
git commit -m "feat(model): implement LightGBM 7-day forecasting for role C"
git push -u origin HEAD
```

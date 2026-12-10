# SMARTSTOCK-FORECASTER — ROLE A HANDOFF

> Tài liệu bàn giao kỹ thuật của thành viên **A – Data Collection & Preprocessing** cho **B (Baseline & Evaluation)** và **C (Forecast Modeling)**.  
> **Trạng thái:** Pipeline A1–A6 đã được chạy với dữ liệu Kaggle ở máy của A; việc bàn giao chính thức chỉ hoàn tất sau khi PR được duyệt và B/C chạy lại thành công.  
> **Ngày soạn:** 13/11/2026. **Phạm vi thí nghiệm:** Store 1, Item 1–20 (cần nhóm chốt phạm vi chính thức).

## 1. Mục đích và giới hạn

**A chịu trách nhiệm:** Nhập dữ liệu, kiểm tra tính hợp lệ, làm sạch/kiểm soát bất thường, lọc phạm vi, tách theo thời gian, tạo đặc trưng 7 ngày an toàn theo thời điểm dự báo và xây kiểm thử tái lập.

**A không chịu trách nhiệm:** Huấn luyện/chọn LightGBM, ETS, quyết định mô hình tốt nhất, tính hiệu quả thực tế của tồn kho, backend hay dashboard.

Nguồn: [Kaggle – Store Item Demand Forecasting Challenge](https://www.kaggle.com/competitions/demand-forecasting-kernels-only/data), file **train.csv** (dữ liệu doanh số). Không nhầm file `test.csv` không có nhãn `sales` của cuộc thi với **Test nội bộ** trích từ `train.csv` lịch sử 2017.

Bộ dữ liệu gốc đã kiểm tra: **913.000 dòng**, 10 cửa hàng, 50 mặt hàng, các cột `date, store, item, sales`, thời gian **2013-01-01 → 2017-12-31**. Trong lần kiểm tra thực tế của A: 0 thiếu dữ liệu, 0 trùng khóa, 0 số bán âm, 1 giá trị doanh số bằng 0 (được giữ lại). Không có ngày thiếu trong phạm vi kiểm tra của pipeline.

**Quan trọng:** Dữ liệu Kaggle **không có lượng tồn kho thực, giao dịch nhập/xuất hay lead time thực**. Các nội dung này do D/E mô phỏng với giả định ghi rõ.

## 2. Đường dẫn dữ liệu duy nhất

Đặt file Kaggle vừa tải (sau khi chấp nhận quy định sử dụng) tại:

```text
smartstock/data/raw_data/train.csv
```

Mọi dữ liệu đầu ra của A chỉ lưu tại:

```text
smartstock/data/processed/
```

**Không commit** `train.csv`, các file `.csv` hoặc `.json` sinh trong `processed/`, file `.env`, notebook chứa dữ liệu nhạy cảm hoặc môi trường `venv`.

## 3. Cách chạy lại từ đầu trên Windows / VS Code

Mở Terminal PowerShell tại thư mục gốc repository (nơi có `requirements.txt`):

```powershell
# 1. Tạo/kích hoạt venv nếu chưa có. Nếu đã kích hoạt (venv) thì bỏ qua.
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Cài dependency và công cụ test.
python -m pip install -r requirements.txt
python -m pip install pytest

# 3. Kiểm tra file Kaggle có đúng vị trí.
Test-Path .\smartstock\data\raw_data\train.csv

# 4. Chạy trực tiếp TOÀN BỘ A1–A6, tái tạo dữ liệu và kiểm tra SHA256.
python -m smartstock.data.scripts.verify_role_a --check-repeat

# 5. Chạy bộ 70 bài kiểm thử của A.
python -m pytest smartstock/tests/test_role_a_data_collection.py smartstock/tests/test_role_a_data_cleaning.py smartstock/tests/test_role_a_data_selection.py smartstock/tests/test_role_a_time_split.py smartstock/tests/test_role_a_forecast_features.py smartstock/tests/test_role_a_integration.py -q

# 6. Sau đó kiểm thử toàn repo để phát hiện lỗi tích hợp liên quan.
python -m pytest -q
```

Nếu môi trường của nhóm sử dụng `.venv` thay vì `venv`, kích hoạt `.\.venv\Scripts\Activate.ps1`, không cần tạo thêm môi trường. Nếu PowerShell chặn script, chạy `Set-ExecutionPolicy -Scope Process Bypass` ở phiên Terminal hiện tại rồi kích hoạt lại.

**Kỳ vọng sau A6:**

```text
A6 PASSED | Selected: 36520 | Train: 29220 | Validation: 5460 | Test: 1840 | Train features: 199780 | Val features: 37380
```

Mỗi người có thể so **SHA256 của chính các file CSV** trong `role_a_verification.json` để đối chiếu tính tái lập. Các trường lưu **đường dẫn tuyệt đối** trong manifest có thể khác nhau giữa các máy; không đòi toàn bộ file JSON phải có hash giống nhau.

## 4. Luồng xử lý và hợp đồng dữ liệu

| Bước | File code | Ý nghĩa |
|---|---|---|
| A1 | `smartstock/data/scripts/data_collection.py` | Đọc CSV, kiểm tra schema/kiểu, audit sơ bộ |
| A2 | `smartstock/data/scripts/data_cleaning.py` | Xác nhận không null/trùng/âm/thiếu ngày và làm sạch theo quy tắc rõ ràng |
| A3 | `smartstock/data/scripts/data_selection.py` | Lấy Store 1, Items 1–20, sắp xếp ổn định |
| A4 | `smartstock/data/scripts/time_split.py` | Tách dữ liệu nguyên thủy theo thời gian, không shuffle |
| A5 | `smartstock/data/scripts/forecast_features.py` | Dựng bảng đặc trưng dự báo trực tiếp h=1..7 |
| A6 | `smartstock/data/scripts/verify_role_a.py` | Tái tạo pipeline và kiểm tra dữ liệu, ngày, SHA256, đặc trưng |

### Schema gốc và các tập chia (A1–A4)

| Trường | Kiểu sau A1 | Ý nghĩa |
|---|---|---|
| `date` | datetime (CSV: `YYYY-MM-DD`) | Ngày ghi nhận doanh số |
| `store` | int | Mã cửa hàng |
| `item` | int | Mã mặt hàng |
| `sales` | int | Lượng bán thực tế ngày đó |

Khóa duy nhất: **(`date`, `store`, `item`)**. Mỗi mặt hàng có **1.826 ngày** giai đoạn 2013–2017.

### Các file đầu ra A3/A4

| File trong `smartstock/data/processed/` | Khoảng ngày | Dòng | Người dùng |
|---|---|---:|---|
| `store1_items20.csv` | 2013-01-01 → 2017-12-31 | 36.520 | A xác minh |
| `train_2013_2016.csv` | 2013-01-01 → 2016-12-31 | 29.220 | B/C huấn luyện |
| `val_2017_01_09.csv` | 2017-01-01 → 2017-09-30 | 5.460 | B/C đánh giá, chọn mô hình |
| `test_2017_10_12.csv` | 2017-10-01 → 2017-12-31 | 1.840 | **Giữ cho đánh giá cuối** |
| `time_split_manifest.json` | Metadata A4 | — | Đối chiếu thời gian, SHA256 |

**Quy tắc:** Không lấy tập Test để tuning, lựa chọn mô hình, thiết kế chính sách dựa trên kết quả Test hoặc thực hiện EDA chọn mặt hàng sau khi đã xem Test.

## 5. Hợp đồng Feature Engineering 7 ngày (A5)

File đầu ra:

| File | Số dòng | Người dùng |
|---|---:|---|
| `train_features_7d.csv` | 199.780 | C huấn luyện model direct multi-horizon |
| `val_features_7d.csv` | 37.380 | C tính dự báo/đánh giá theo từng horizon |
| `feature_manifest.json` | — | Feature schema, nhãn, số dòng và hash |

**Mỗi dòng = một cặp (`origin_date`, `forecast_date`) của một mặt hàng cho một `horizon` 1..7.** Một origin đủ 7 ngày tạo 7 dòng. Số mẫu vì vậy *không* đồng nghĩa với số ngày lịch duy nhất; các cửa sổ dự báo có chồng lấn.

- `origin_date`: ngày cuối cùng có thể biết doanh số khi đưa ra dự báo.
- `forecast_date`: ngày muốn dự đoán, luôn `forecast_date = origin_date + horizon ngày`.
- `horizon`: số ngày dự đoán trước (`1..7`).
- `target_sales`: **nhãn thực tế**, chỉ dùng để huấn luyện/đánh giá, **tuyệt đối không dùng làm feature X**.

**Các cột feature cho mô hình** (đúng theo `MODEL_FEATURE_COLUMNS` trong `forecast_features.py`):

```python
MODEL_FEATURE_COLUMNS = [
    "store", "item", "horizon", "target_day_of_week", "target_month",
    "target_year", "target_is_weekend", "lag_1", "lag_7", "lag_14",
    "lag_28", "rolling_mean_7", "rolling_mean_28",
]
LABEL_COLUMN = "target_sales"
```

**Quy ước lag rất quan trọng:** Lag và rolling **neo tại `origin_date`**, không phải `forecast_date`:

- `lag_1`: doanh số **ngay tại origin_date**.
- `lag_7`: doanh số tại **origin_date - 6 ngày**.
- `lag_14`: doanh số tại **origin_date - 13 ngày**.
- `lag_28`: doanh số tại **origin_date - 27 ngày**.
- `rolling_mean_7`: trung bình 7 ngày kết thúc ở origin_date.
- `rolling_mean_28`: trung bình 28 ngày kết thúc ở origin_date.
- `target_day_of_week`, `target_month`, `target_year`, `target_is_weekend`: lấy từ **ngày dự báo** (biết trước từ lịch), an toàn.

Đây là **quy ước riêng của pipeline**. Người C không được hiểu `lag_1` là doanh số ngày `forecast_date - 1` trong mọi horizon.

**Validation theo rolling-origin:** Khi dự báo 7 ngày từ một origin ở giữa Validation, hệ thống chỉ dùng doanh số Validation **đã quan sát trước hoặc tại origin**, không sử dụng doanh số thực tế của 7 ngày tương lai trong feature. Trong thí nghiệm hiện tại có **267 origin × 20 item × 7 horizon = 37.380 dòng**. B và C cần thống nhất cùng mốc origin/horizon để so sánh công bằng.

**A5 không tạo Test features.** Tập Test giữ để nhóm đánh giá cuối khi đã chốt mô hình và quy trình; không dùng nhãn Test để tính bất kỳ feature dự đoán nào.

## 6. Bàn giao trực tiếp cho thành viên B

B nhận được **code và dữ liệu được tạo lại** chứ không phải CSV gửi tay. Sau khi A merge PR, B:

1. Clone hoặc pull `main`, cài dependencies, đặt Kaggle `train.csv` đúng chỗ, chạy lệnh ở mục 3.
2. Đối chiếu Train/Val/Test và ngày tháng theo mục 4; báo lại nếu không ra đúng số dòng.
3. Sử dụng lịch sử Train và Validation với quy tắc rolling-origin để xây **Last Value** và **Seasonal Naive**, dự báo cùng horizon 7 ngày.
4. Đánh giá **MAE/WAPE** tổng hợp và theo từng mặt hàng/horizon; xử lý WAPE mẫu số bằng 0.
5. Bàn giao **cùng bộ origin/horizon và công thức metrics** cho C để đối chiếu trên đúng cùng mẫu Validation.

**Không bắt buộc B sử dụng `train_features_7d.csv`** vì hai baseline thường chỉ cần doanh số lịch sử. Notebook baseline cũ là tài liệu tham khảo; phải kiểm tra tương thích với pipeline mới.

## 7. Bàn giao trực tiếp cho thành viên C

C nhận cả dữ liệu A4 và bảng A5, sau khi A merge PR:

1. Chạy pipeline và đối chiếu `train_features_7d.csv` / `val_features_7d.csv`.
2. Với LightGBM, `X = df[MODEL_FEATURE_COLUMNS]`, `y = df["target_sales"]`. Không đưa `origin_date`, `forecast_date`, `target_sales` vào X; hai cột ngày được giữ để gộp/đối chiếu dự báo.
3. Huấn luyện trên Train, chọn model/siêu tham số bằng Validation; không học từ nhãn Test.
4. So MAE/WAPE với B **cùng origin, item, forecast_date, horizon**. ETS có thể dùng series gốc thay vì các feature bảng.
5. Xuất dự báo theo hợp đồng nhóm đã thống nhất, tối thiểu có `item_id`, `origin_date`, `forecast_date`, `horizon`, `predicted_sales`, `model_name`.

B/C phải kiểm tra thêm cách triển khai feature trong giai đoạn **inference thực**: không có `target_sales` tương lai; chỉ có lịch sử đến origin và biến lịch đã biết.

## 8. Báo cáo kết quả A6 và phạm vi khẳng định

Bằng chứng người A đã gửi:

```text
A6 PASSED | Selected: 36520 | Train: 29220 | Validation: 5460 | Test: 1840 | Train features: 199780 | Val features: 37380
reproduced_same_sha256: true
```

Bằng chứng trên xác nhận việc chạy lại **cùng dữ liệu, cùng mã nguồn/môi trường hiện tại** cho file CSV đầu ra nhất quán. Đây **không phải** kiểm chứng hiệu năng dự báo, cũng chưa chứng minh có thể chạy trên máy B/C nếu họ chưa tự chạy.

Kiểm tra trước nghiệm thu:

- [ ] 70/70 test riêng của A đạt trên nhánh muốn merge.
- [ ] `python -m pytest -q` không có lỗi hồi quy liên quan trong repo.
- [ ] A6 `--check-repeat` đạt, SHA256 file CSV được đối chiếu.
- [ ] Đường dẫn dữ liệu và `.gitignore` bảo vệ CSV/JSON.
- [ ] B/C xác nhận nhận được đúng schema và cách tính lag/horizon.
- [ ] PR được review, CI và merge vào nhánh chung theo quy trình nhóm.
- [ ] B hoặc C tự tái tạo kết quả bằng hướng dẫn này.

## 9. Tài liệu liên quan

- [A1](ROLE_A_STEP1.md) · [A2](ROLE_A_STEP2.md) · [A3](ROLE_A_STEP3.md) · [A4](ROLE_A_STEP4.md) · [A5](ROLE_A_STEP5.md) · [A6](ROLE_A_STEP6.md)
- [Thiết kế dữ liệu](design/DATA_NOTES.md) (cần nhóm bảo đảm nội dung khớp pipeline thật).
- [Kế hoạch và phân công sáu thành viên](TEAM_PLAN.md).
- [Cài đặt](SETUP.md).

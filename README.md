# SMARTSTOCK-FORECASTER

**Đề tài:** SmartStock – Dự báo nhu cầu theo ngày và đề xuất bổ sung hàng cho một nhóm mặt hàng tại một điểm bán.

**Nhóm:** 6 thành viên.

> Tài liệu trình bày và demo tại thư mục gốc dự án. Số liệu Validation và dự báo dưới đây là kết quả đã ghi nhận; bảng Test và KPI cuối kỳ cần đối chiếu trực tiếp với CSV của phiên bản đang chạy. Không sử dụng số liệu mô phỏng như kết quả vận hành kho thực tế.

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
2. [Kiến trúc và mã nguồn](#2-kiến-trúc-và-mã-nguồn)
3. [Dữ liệu và tiền xử lý](#3-dữ-liệu-và-tiền-xử-lý)
4. [Baseline và mô hình dự báo](#4-baseline-và-mô-hình-dự-báo)
5. [Huấn luyện và đánh giá](#5-huấn-luyện-và-đánh-giá)
6. [Dự báo 7 ngày](#6-dự-báo-7-ngày)
7. [Tồn kho và mô phỏng](#7-tồn-kho-và-mô-phỏng)
8. [Backend và Frontend](#8-backend-và-frontend)
9. [Kiểm thử](#9-kiểm-thử)
10. [Hướng dẫn demo](#10-hướng-dẫn-demo)
11. [Kết luận](#11-kết-luận)

## 1. Giới thiệu

### 1.1. Bài toán

Doanh nghiệp cần cân bằng khả năng đáp ứng nhu cầu và lượng hàng lưu kho. Ngưỡng đặt hàng cố định có thể không thích ứng với nhu cầu biến động. SmartStock sử dụng lịch sử doanh số để dự báo nhu cầu từng ngày, sau đó hỗ trợ quyết định bổ sung hàng. Dự báo là chức năng trọng tâm; sổ kho và giao diện là các chức năng hỗ trợ.

### 1.2. Mục tiêu và phạm vi

- Dự báo 7 ngày cho 20 mặt hàng tại Store 01.
- So sánh Last Value, Seasonal Naive, LightGBM và ETS bằng MAE, WAPE.
- Lựa chọn mô hình bằng Validation, đánh giá độc lập trên Test.
- Tính tồn kho an toàn, đề xuất bổ sung và so sánh hai chính sách tồn kho.
- Tích hợp API, sổ kho và Dashboard.

Nguồn: [Kaggle Store Item Demand Forecasting](https://www.kaggle.com/competitions/demand-forecasting-kernels-only). Dữ liệu chỉ có doanh số, không có tồn kho thực tế, giá bán hay chương trình khuyến mãi. Do đó kết quả tồn kho là mô phỏng; doanh số lịch sử được dùng làm đại diện nhu cầu.

## 2. Kiến trúc và mã nguồn

### Flowchart 1 — Luồng hoạt động tổng thể A–F

```mermaid
flowchart TD
    K[Kaggle: train.csv] --> A[A: Data Pipeline]
    A --> B[B: Last Value / Seasonal Naive]
    A --> C[C: LightGBM / ETS]
    B --> V[So sánh Validation]
    C --> V
    V --> M[Chọn LightGBM và refit]
    M --> P[Forecast CSV / JSON]
    P --> D[D: Inventory Simulation]
    P --> E[E: FastAPI]
    D --> E
    DB[(SQLite: sổ kho)] <--> E
    E <--> F[F: Web Dashboard]
    F <--> U[Người quản lý]
```

| Vai trò | Nhiệm vụ | Đầu ra |
|---|---|---|
| A | Thu thập, làm sạch, chia tập | Dữ liệu theo thời gian |
| B | Baseline | Dự báo cơ sở, MAE/WAPE |
| C | Huấn luyện, chọn mô hình | Model, forecast, sai số Validation |
| D | Chính sách và mô phỏng kho | KPI, đề xuất bổ sung |
| E | Backend và sổ kho | API JSON |
| F | Frontend | Dashboard tương tác |

### 2.1. Cây thư mục

```text
SmartStock-Forecaster/
├── .github/workflows/          # CI
├── backend/                    # FastAPI và nghiệp vụ
│   ├── api.py
│   └── planning.py
├── frontend/                   # Web Dashboard
│   └── src/App.tsx
├── smartstock/
│   ├── config.py
│   ├── data/
│   │   ├── raw_data/           # train.csv cục bộ
│   │   ├── processed/          # Kết quả xử lý cục bộ
│   │   ├── scripts/            # Thu thập, tiền xử lý
│   │   └── ledger.py           # Sổ kho
│   ├── model/
│   │   ├── algorithms/         # Baseline, LightGBM, ETS, đánh giá
│   │   ├── features.py
│   │   ├── model_registry.py
│   │   ├── forecast_service.py
│   │   └── saved_models/       # Model cục bộ sau training
│   ├── simulation/             # Policies, simulator, metrics
│   ├── scripts/                # Training, forecast, evaluation
│   └── tests/
├── demo_assets/                # CSV kết quả đóng gói demo
├── docs/                       # Tài liệu kỹ thuật
├── report/                     # Báo cáo và kết quả
├── setup_demo.ps1
├── start_backend.ps1
├── start_frontend.ps1
├── requirements.txt
├── README.md
└── REPORT.md                   # Tài liệu này
```

Cây trên là cấu trúc logic rút gọn, không phải bản liệt kê Git tự động. Kiểm tra phiên bản thực tế bằng `git ls-tree --name-only HEAD` và `git ls-files smartstock backend frontend`.

**Công nghệ:** Python, Pandas, NumPy, LightGBM, Statsmodels, Joblib, FastAPI, SQLite, TypeScript, Vite, Pytest, Git/GitHub.

## 3. Dữ liệu và tiền xử lý

### 3.1. Dataset

| Thuộc tính | Giá trị |
|---|---|
| Số dòng gốc | 913.000 |
| Cửa hàng / mặt hàng gốc | 10 / 50 |
| Thời gian | 2013-01-01 đến 2017-12-31 |
| Cột | date, store, item, sales |
| Thiếu / trùng khóa / sales âm (kiểm tra đã ghi nhận) | 0 / 0 / 0 |
| Phạm vi chọn | Store 1, Item 1–20 |
| Số dòng sau chọn | 36.520 |

`date` là ngày; `store` và `item` là mã định danh; `sales` là số lượng bán trong ngày. Khóa logic là `(store,item,date)`.

### 3.2. Quy trình A

Đọc CSV → kiểm tra schema, thiếu, trùng, sales âm → lọc phạm vi → sắp xếp theo mặt hàng và ngày → kiểm tra tính liên tục → chia tập theo thời gian → bàn giao.

| Tập | Thời gian | Số dòng ngày | Mục đích |
|---|---|---:|---|
| Train | 2013–2016 | 29.220 | Học tham số |
| Validation | 2017-01-01–2017-09-30 | 5.460 | Chọn mô hình |
| Test | 2017-10-01–2017-12-31 | 1.840 | Đánh giá độc lập |

Không chia ngẫu nhiên vì dữ liệu chuỗi thời gian phải giữ quan hệ quá khứ–tương lai.

### Flowchart 2 — Chuẩn bị dữ liệu (A)

```mermaid
flowchart TD
 A[train.csv] --> B[Kiểm tra schema và chất lượng]
 B --> C{Dữ liệu hợp lệ?}
 C -- Không --> D[Báo lỗi và kiểm tra nguồn]
 C -- Có --> E[Lọc Store 01 và Item 01-20]
 E --> F[Sắp xếp và kiểm tra chuỗi ngày]
 F --> G[Chia theo thời gian]
 G --> H[Train 29220 dòng]
 G --> I[Validation 5460 dòng]
 G --> J[Test 1840 dòng]
 H --> K[Bàn giao B và C]
 I --> K
 J --> L[Giữ riêng để đánh giá cuối]
```

### 3.3. Feature engineering của LightGBM

Tại ngày gốc t, dự báo ngày t+h với h=1…7. Nhãn y là sales tại t+h.

| Nhóm | Đặc trưng |
|---|---|
| Định danh | store, item |
| Horizon | horizon |
| Lịch | origin_day_of_week, target_day_of_week, target_month, target_day_of_year |
| Lag | lag_1, lag_7, lag_14, lag_28 |
| Rolling | rolling_mean_7, rolling_mean_28 |

Tổng cộng 13 đặc trưng. Theo quy ước code, lag_1 là sales tại t, lag_7 là sales tại t−6; rolling chỉ dùng lịch sử đến t. Các đặc trưng lịch của ngày đích biết trước được. Không sử dụng sales tương lai làm đầu vào.

| Ma trận | Kích thước |
|---|---|
| X_train | 199.780 × 13 |
| y_train | 199.780 |
| X_validation | 37.380 × 13 |
| X_refit | 238.000 × 13 |
| X_forecast | 140 × 13 |

Mở `smartstock/model/features.py` để giải thích `MODEL_FEATURES`, lag, rolling và tạo ma trận.

## 4. Baseline và mô hình dự báo

### 4.1. Last Value

Dùng doanh số quan sát cuối cùng tại ngày gốc t cho mọi horizon: `y_hat(t+h) = y(t)`. Không cần huấn luyện tham số. Đơn giản nhưng không phản ánh mùa vụ.

### 4.2. Seasonal Naive

Dùng giá trị của cùng ngày trong tuần trước: `y_hat(t+h) = y(t+h−7)` với h=1…7. Phản ánh chu kỳ tuần, nhưng không học xu hướng phức tạp.

### 4.3. LightGBM

Gradient Boosting trên cây quyết định. Các cây được xây dựng tuần tự để cải thiện dự đoán theo gradient của hàm mất mát. Dự đoán là tổng đóng góp của các cây, có điều chỉnh learning rate. Một mô hình dùng chung cho 20 mặt hàng, nhận 13 đặc trưng và horizon để dự báo trực tiếp từng ngày.

| Tham số | Giá trị | Ý nghĩa |
|---|---:|---|
| n_estimators | 180 | Số cây boosting |
| learning_rate | 0.05 | Mức đóng góp mỗi bước |
| num_leaves | 31 | Số lá tối đa mỗi cây |
| min_child_samples | 20 | Số mẫu tối thiểu tại lá |
| random_state | 42 | Tái lập thực nghiệm |
| n_jobs | 2 | Luồng xử lý |

Source: `smartstock/model/algorithms/lightgbm_model.py`. Giải thích `fit()` nhận X,y; `predict()` trả về doanh số dự báo. Không nhầm boosting với Random Forest (các cây độc lập).

### 4.4. ETS

Mô hình thống kê làm trơn mũ Holt–Winters, xu hướng và mùa vụ cộng, chu kỳ 7 ngày. Mỗi mặt hàng có một chuỗi riêng (20 mô hình). Level biểu diễn mức nền, trend biểu diễn xu hướng, seasonal biểu diễn dao động theo tuần. Alpha, beta, gamma điều chỉnh mức cập nhật các thành phần. Khi đánh giá rolling, trạng thái được cập nhật bằng quan sát đã có tại ngày gốc, không dùng doanh số sau ngày gốc.

Source: `smartstock/model/algorithms/ets_model.py`. ETS phù hợp chuỗi có cấu trúc mùa vụ; LightGBM linh hoạt hơn khi có nhiều đặc trưng.

## 5. Huấn luyện và đánh giá

### 5.1. Quy trình

Train → tạo feature/nhãn → fit LightGBM và ETS → rolling-origin Validation → so sánh với Baseline → chọn WAPE thấp nhất → refit LightGBM trên Train+Validation → lưu model → đánh giá Test độc lập.

Rolling origin: dịch ngày gốc theo thời gian, tại mỗi gốc dự báo 7 ngày; chỉ sử dụng thông tin đã quan sát. Validation có 267 gốc × 20 mặt hàng × 7 horizon = 37.380 dự báo cho mỗi phương pháp.

### Flowchart 3 — Huấn luyện và lựa chọn mô hình (B/C)

```mermaid
flowchart TD
 A[Train] --> B[Tạo feature và nhãn]
 B --> C[Fit LightGBM]
 A --> D[Fit ETS từng item]
 A --> E[Last Value và Seasonal Naive]
 C --> F[Rolling-origin Validation]
 D --> F
 E --> F
 F --> G[Tính MAE và WAPE]
 G --> H[Chọn WAPE thấp nhất: LightGBM]
 H --> I[Refit Train + Validation]
 I --> J[Lưu model và metadata]
 J --> K[Đánh giá Test độc lập]
```

### 5.2. Metrics

- MAE = sum(|actual − predicted|) / n. Đơn vị sản phẩm, càng nhỏ càng tốt.
- WAPE (%) = 100 × sum(|actual − predicted|) / sum(|actual|). Càng nhỏ càng tốt; mẫu số phải khác 0.
- WAPE là sai số tuyệt đối tổng hợp theo quy mô nhu cầu, không phải tỷ lệ dự báo đúng.

### 5.3. Kết quả Validation đã ghi nhận

| Mô hình | MAE | WAPE (%) | Hạng |
|---|---:|---:|---:|
| LightGBM | 6.0761 | 10.7753 | 1 |
| ETS | 6.5540 | 11.6228 | 2 |
| Seasonal Naive | 8.5208 | 15.1108 | 3 |
| Last Value | 11.6557 | 20.6701 | 4 |

LightGBM giảm WAPE khoảng 28,69% tương đối so với Seasonal Naive, baseline tốt nhất. Đây là lý do chọn mô hình, không phải bảo đảm LightGBM luôn tốt nhất ở mọi mặt hàng hoặc mọi giai đoạn.

### 5.4. Lưu model và Test

Refit Train+Validation: 34.680 dòng ngày, 238.000 mẫu học, 13 feature, dữ liệu đến 2017-09-30. Model cục bộ `smartstock/model/saved_models/lightgbm_v1.joblib` và metadata `lightgbm_v1.json`. Không commit model nhị phân hoặc tải joblib không đáng tin cậy.

Test chỉ dùng để đánh giá sau khi lựa chọn mô hình; không dùng Test để chỉnh tham số. Mở kết quả cuối kỳ trực tiếp khi trình bày:

```powershell
Import-Csv demo_assets/benchmark_metrics_overall.csv | Format-Table -AutoSize
Import-Csv demo_assets/final_test_metrics_overall.csv | Format-Table -AutoSize
```

**Kết quả Test:** đọc bảng CSV trên hoặc trang Đánh giá AI. Chưa chép số liệu Test vào tài liệu vì chưa đối chiếu được CSV cuối cùng. So sánh MAE/WAPE và nhận xét khả năng tổng quát hóa; không tự thay đổi mô hình theo Test.

## 6. Dự báo 7 ngày

Ngày gốc 2017-09-30; dự báo 2017-10-01 đến 2017-10-07. 20 mặt hàng × 7 = 140 dòng. Schema: `store,item_id,origin_date,forecast_date,horizon,predicted_sales,model_name`.

| Ngày | Item 01 – dự báo |
|---|---:|
| 01/10 | 26.449533 |
| 02/10 | 18.180501 |
| 03/10 | 20.390380 |
| 04/10 | 20.298190 |
| 05/10 | 21.611064 |
| 06/10 | 23.365269 |
| 07/10 | 25.178095 |
| **Tổng** | **155.473032** |

Kết quả đã xác nhận qua Terminal C6 PASSED và API HTTP 200. Số dự báo là kỳ vọng dạng số thực; lượng đặt hàng thực tế cần quy đổi theo đơn vị hàng.

File đầu ra: `smartstock/data/processed/role_c_forecast_7d.csv` và `.json`. Demo đóng gói CSV trong `demo_assets/`. D sử dụng dự báo và sai số Validation; E cung cấp API; F hiển thị biểu đồ.

### Flowchart 4 — Inference và bàn giao dự báo (C)

```mermaid
flowchart TD
 A[Lịch sử đến ngày gốc] --> B[Tạo lưới 20 item x 7 horizon]
 B --> C[Tạo 13 feature mỗi dòng]
 M[Model joblib và metadata] --> D[Kiểm tra schema và predict]
 C --> D
 D --> E[140 giá trị dự báo]
 E --> F[CSV và JSON]
 F --> G[D: Chính sách tồn kho]
 F --> H[E: Forecast API]
 H --> I[F: Biểu đồ nhu cầu]
```

## 7. Tồn kho và mô phỏng

### 7.1. Khái niệm

- On-hand: hàng hiện có; on-order: hàng đã đặt chưa nhận.
- Inventory position (IP): tồn kho hiện có cộng hàng đang về, điều chỉnh theo nghĩa vụ chưa đáp ứng nếu mô hình có theo dõi.
- Lead time L: thời gian từ đặt đến nhận hàng.
- Safety stock: lượng dự phòng sai số nhu cầu.
- Lost sales: nhu cầu không được đáp ứng trong mô phỏng.

### 7.2. Hai chính sách

Fixed Threshold: sử dụng ngưỡng từ dữ liệu Train để quyết định đặt hàng. Forecast Policy: sử dụng dự báo nhu cầu tương lai và tồn kho an toàn để xác định mức mục tiêu. So sánh trong cùng điều kiện nhu cầu, lead time, tồn kho ban đầu và quy tắc mô phỏng.

Với chính sách kiểm tra hàng ngày, thời gian bảo vệ là L+1. Công thức minh họa chính sách dự báo:

```text
sigma = độ lệch chuẩn sai số Validation horizon 1
SS = ceil(z × sigma × sqrt(L+1))
S  = ceil(tổng dự báo L+1 ngày + SS)
Q  = max(0, S − IP)
```

Ví dụ đã ghi nhận Item 01, L=2, z=1.65, sigma≈4.943: nhu cầu 3 ngày≈65.02, SS=15, S=81. Nếu IP=210 thì Q=0. Công thức trên mô tả chính sách mô phỏng; cần đối chiếu endpoint đề xuất hàng hiện hành vì API ở bản source cũ từng dùng tổng dự báo L ngày và safety stock nhập tay.

### Flowchart 5 — Chính sách bổ sung hàng (D)

```mermaid
flowchart TD
 A[Lead time L và hệ số z] --> B[Tính safety stock từ sigma Validation]
 C[Dự báo L+1 ngày] --> D[Tính mức tồn kho mục tiêu S]
 B --> D
 E[Vị thế tồn kho IP] --> F{S lớn hơn IP?}
 D --> F
 F -- Có --> G[Đề xuất Q = S - IP]
 F -- Không --> H[Không đặt thêm: Q = 0]
```

Sơ đồ mô tả chính sách mô phỏng; không mặc định endpoint Backend hiện hành có cùng công thức.

### 7.3. Chu trình mô phỏng

Nhận hàng đến hạn → đáp ứng nhu cầu trong giới hạn tồn kho → ghi nhận lost sales → tính tồn kho cuối ngày và vị thế kho → áp dụng chính sách đặt hàng → chuyển ngày tiếp theo. Kiểm tra thứ tự chính xác trong `smartstock/simulation/simulator.py` khi trình bày source.

| KPI | Ý nghĩa |
|---|---|
| Fill rate | Tổng nhu cầu được đáp ứng / tổng nhu cầu |
| Stockout day rate | Số ngày thiếu hàng / số ngày mô phỏng |
| Average on-hand | Tồn kho cuối ngày bình quân |
| Lost sales | Tổng nhu cầu không đáp ứng |
| Number of orders | Số lần đặt hàng |
| Days of stock | Tồn kho bình quân / nhu cầu bình quân ngày |

Đọc kết quả thực nghiệm cuối kỳ:

```powershell
Import-Csv demo_assets/simulation_metrics_overall.csv | Format-Table -AutoSize
Import-Csv demo_assets/simulation_metrics_by_item.csv | Select-Object -First 6 | Format-Table -AutoSize
```

Không khẳng định Forecast Policy luôn tốt hơn. Cần phân tích đánh đổi giữa giảm tồn kho, mức đáp ứng và số lần đặt hàng. Chưa điền KPI tổng vì CSV cuối kỳ chưa được kiểm tra trực tiếp. Kịch bản tương tác trên Web có thể khác thực nghiệm offline; không so sánh hai bộ KPI như cùng một thí nghiệm.

Source: `smartstock/simulation/policies.py`, `simulator.py`, `metrics.py`.

### Flowchart 6 — Mô phỏng tồn kho theo ngày (D)

```mermaid
flowchart TD
 A[Khởi tạo tồn kho và chính sách] --> B[Nhận hàng đến hạn]
 B --> C[Đọc nhu cầu ngày hiện tại]
 C --> D[Đáp ứng trong giới hạn hàng có sẵn]
 D --> E[Ghi nhận tồn cuối ngày và lost sales]
 E --> F[Tính IP và quyết định đặt hàng]
 F --> G[Ghi lịch hàng về và log ngày]
 G --> H{Còn ngày mô phỏng?}
 H -- Có --> B
 H -- Không --> I[Tính KPI và so sánh chính sách]
```

## 8. Backend và Frontend

### 8.1. Backend

FastAPI nhận request, kiểm tra tham số, gọi service/nghiệp vụ và trả JSON. SQLite lưu dữ liệu sổ kho mô phỏng. Giao dịch IN/OUT cập nhật tồn kho, mã giao dịch duy nhất hỗ trợ chống ghi trùng; cần từ chối xuất vượt tồn kho.

Endpoint đã xác nhận thực tế:

```http
GET /forecast?item_id=1&days=7
```

HTTP 200; `source: csv`, `is_mock: false`, `forecast` chứa kết quả LightGBM. Đây là dự báo đã lưu, không phải huấn luyện hoặc inference trực tiếp mỗi lần gọi API. `is_mock=false` không có nghĩa tồn kho là dữ liệu doanh nghiệp thật.

Swagger: http://127.0.0.1:8001/docs . Dùng danh sách endpoint hiện hành để kiểm thử các chức năng khác, tránh dựa vào đường dẫn cũ.

### Flowchart 7 — Giao dịch nhập xuất kho (E)

```mermaid
flowchart TD
 A[Yêu cầu IN hoặc OUT] --> B[Kiểm tra mã giao dịch và dữ liệu]
 B --> C{Giao dịch trùng?}
 C -- Có --> D[Không ghi nhận lần hai]
 C -- Không --> E{Dữ liệu hợp lệ và đủ hàng nếu OUT?}
 E -- Không --> F[Từ chối giao dịch]
 E -- Có --> G[Ghi giao dịch và cập nhật tồn kho]
 G --> H[SQLite]
 H --> I[Trả kết quả cho giao diện]
```

### 8.2. Frontend

Giao diện Web hiển thị tổng quan, tồn kho/giao dịch, dự báo nhu cầu, đề xuất bổ sung, mô phỏng và đánh giá AI. Người dùng chọn mặt hàng và tham số; Frontend gọi Backend và hiển thị bảng/biểu đồ. Source tham khảo `frontend/src/App.tsx`.

### Flowchart 8 — Luồng request và response (E/F)

```mermaid
flowchart TD
 A[Người dùng chọn chức năng] --> B[Frontend gửi HTTP request]
 B --> C[FastAPI kiểm tra tham số]
 C --> D{Loại nghiệp vụ}
 D -- Dự báo --> E[Đọc forecast CSV]
 D -- Tồn kho --> F[Đọc hoặc ghi SQLite]
 D -- Mô phỏng --> G[Module simulation]
 E --> H[JSON response]
 F --> H
 G --> H
 H --> I[Frontend cập nhật bảng và biểu đồ]
```

Ví dụ đã kiểm chứng: GET /forecast?item_id=1&days=7 trả HTTP 200, source=csv, is_mock=false. Các nhánh khác là sơ đồ logic, cần đối chiếu endpoint hiện hành khi demo.

### 8.3. Triển khai demo

`demo_assets/` chứa forecast, sigma Validation, benchmark, Test và KPI mô phỏng. `setup_demo.ps1` chuẩn bị môi trường, dữ liệu demo và SQLite. Bản demo dùng forecast lưu sẵn; không yêu cầu model nhị phân để xem dự báo. Một số kịch bản mô phỏng có thể cần CSV Kaggle gốc, kiểm tra theo phiên bản hiện hành.

## 9. Kiểm thử

| Hạng mục | Điều cần kiểm tra |
|---|---|
| Data | Schema, thiếu, trùng, chia thời gian |
| Forecast | Feature đúng, không leakage, 140 dòng, 7 ngày/item |
| Inventory | Không tồn âm, giao dịch trùng, xuất vượt tồn |
| Simulation | Lead time, lượng đặt không âm, KPI hợp lệ |
| API | HTTP 200 với tham số hợp lệ, lỗi khi thiếu tham số |
| Frontend | Build thành công, hiển thị dữ liệu API |

Kết quả tích hợp đã ghi nhận trước đây: 123 pytest passed, 143 warnings; Vite build thành công, có cảnh báo bundle lớn và báo cáo npm audit. Đây không phải lần chạy mới; kiểm tra lại trước khi báo cáo. Không tuyên bố mọi trang đã được xác minh trên clean clone.

```powershell
python -m pytest -q
Push-Location frontend
npm run build
Pop-Location
```

## 10. Hướng dẫn demo

### 10.1. Chuẩn bị

PowerShell tại thư mục gốc dự án. Nếu đã cài đặt thành công thì không cần setup lại. Setup có thể khởi tạo dữ liệu demo; không chạy trên kho cần giữ giao dịch mà chưa sao lưu.

```powershell
cd "$HOME\Downloads\SmartStock-Forecaster"
git status
git log -1 --oneline
# Chỉ khi cần chuẩn bị môi trường demo mới:
powershell -ExecutionPolicy Bypass -File setup_demo.ps1
```

Terminal 1:

```powershell
powershell -ExecutionPolicy Bypass -File start_backend.ps1
```

Terminal 2:

```powershell
powershell -ExecutionPolicy Bypass -File start_frontend.ps1
```

Web: http://localhost:5173 — Swagger: http://127.0.0.1:8001/docs . Giữ hai terminal chạy. Terminal 3 dùng cho Python.

### 10.2. Thứ tự trình bày

| Thứ tự | Mở gì | Trình bày / thao tác |
|---|---|---|
| 1 | REPORT.md, mục 1–2 | Bài toán, mục tiêu, kiến trúc A–F |
| 2 | CSV gốc, mục 3 | 4 cột, lọc Store 1, chia thời gian |
| 3 | baselines.py | Hai phương pháp cơ sở |
| 4 | features.py, lightgbm_model.py, ets_model.py | 13 feature, fit/predict, khác biệt hai mô hình |
| 5 | Trang Đánh giá AI | MAE/WAPE, chọn LightGBM, phân biệt Validation/Test |
| 6 | Trang Dự báo nhu cầu | Item 01, 7 ngày, tổng khoảng 155.47 |
| 7 | Trang đề xuất bổ sung | Thay mặt hàng/lead time, giải thích safety stock và Q |
| 8 | Trang mô phỏng | So sánh chính sách, giải thích KPI và đánh đổi |
| 9 | Trang tồn kho | Kiểm tra nhập/xuất trên dữ liệu demo; tránh thay đổi dữ liệu cần giữ |
| 10 | Swagger /forecast | item_id=1, days=7, Execute, HTTP 200 |
| 11 | Terminal kiểm thử | pytest, build; kết luận và hạn chế |

### 10.3. Lệnh xem dữ liệu và kết quả nhanh

```powershell
.\.venv\Scripts\Activate.ps1
$kaggle = "$HOME\Downloads\demand-forecasting-kernels-only\train.csv"
Test-Path $kaggle
Import-Csv demo_assets/benchmark_metrics_overall.csv | Format-Table -AutoSize
Import-Csv demo_assets/final_test_metrics_overall.csv | Format-Table -AutoSize
Import-Csv demo_assets/simulation_metrics_overall.csv | Format-Table -AutoSize
$f = Import-Csv demo_assets/role_c_forecast_7d.csv
$f | Where-Object item_id -eq '1' | Format-Table -AutoSize
Write-Host "Forecast rows:" $f.Count
Invoke-RestMethod 'http://127.0.0.1:8001/forecast?item_id=1&days=7' | ConvertTo-Json -Depth 8
```

### 10.4. Lệnh tái lập training 

Cần dataset Kaggle gốc và môi trường Python đầy đủ. Các lệnh có thể ghi đè kết quả cục bộ; nên chạy trước buổi báo cáo hoặc trên bản sao. Không cần chạy lại toàn bộ trong demo thông thường.

```powershell
python -m smartstock.scripts.training --model lightgbm --source kaggle --kaggle-train "$kaggle"
python -m smartstock.scripts.training --model ets --source kaggle --kaggle-train "$kaggle"
python -m smartstock.scripts.compare_models --source kaggle --kaggle-train "$kaggle" --predictions smartstock/data/processed/role_c_lightgbm_predictions.csv --predictions smartstock/data/processed/role_c_ets_predictions.csv
python -m smartstock.scripts.save_model --source kaggle --kaggle-train "$kaggle"
python -m smartstock.scripts.forecast --source kaggle --kaggle-train "$kaggle"
python -m smartstock.scripts.verify_role_c
```

Kỳ vọng C6 PASSED, 20 items, 140 forecasts, origin 2017-09-30. Nếu CLI khác phiên bản, dùng `python -m smartstock.scripts.forecast --help` và kiểm tra README. Không chạy lại Test chỉ để chọn mô hình.

## 11. Kết luận

SmartStock kết hợp dữ liệu chuỗi thời gian, mô hình dự báo và nghiệp vụ tồn kho trong ứng dụng Web. LightGBM có WAPE Validation thấp nhất trong bốn phương pháp đã so sánh. Kết quả dự báo 7 ngày được lưu và cung cấp qua API. Mô phỏng cho phép khảo sát tác động của chính sách đặt hàng, nhưng không chứng minh hiệu quả kinh tế thực tế khi chưa có dữ liệu kho doanh nghiệp.

Hạn chế: một cửa hàng, 20 mặt hàng, dữ liệu lịch sử 2013–2017, thiếu giá/khuyến mãi/tồn kho thực tế, dự báo điểm chưa có khoảng bất định đầy đủ. Hướng phát triển: dữ liệu cập nhật, nhiều cửa hàng, biến ngoại sinh, dự báo xác suất, chi phí đặt/lưu/thiếu hàng, theo dõi drift và tái huấn luyện có kiểm soát.


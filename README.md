# SmartStock-Forecaster

**Đồ án Smart Logistics | Dự báo nhu cầu bán hàng theo ngày và đề xuất bổ sung hàng cho một điểm bán**

> **Trọng tâm:** dự báo nhu cầu **7 ngày tiếp theo** bằng dữ liệu bán hàng lịch sử, so sánh với các phương pháp cơ sở (*baseline*), rồi đánh giá chính sách đặt hàng trong **môi trường mô phỏng tồn kho**. Phân hệ nhập–xuất/sổ kho chỉ phục vụ bài toán đề xuất đặt hàng, không phải hệ thống ERP đầy đủ.

## 1. Vấn đề và mục tiêu

Đặt hàng theo kinh nghiệm hoặc ngưỡng tồn cố định có thể dẫn đến thiếu hàng khi nhu cầu tăng và dư tồn khi nhu cầu giảm. SmartStock-Forecaster hướng tới một quy trình có thể kiểm chứng:

1. Phân tích lịch sử bán hàng theo ngày của từng mặt hàng.
2. Dự báo số lượng bán cho **7 ngày kế tiếp**.
3. Tính đề xuất bổ sung hàng dựa trên dự báo, vị thế tồn kho, thời gian chờ hàng và tồn an toàn.
4. So sánh sai số dự báo với baseline; so sánh chính sách đặt hàng dựa trên dự báo với chính sách theo ngưỡng trong **cùng điều kiện mô phỏng**.
5. Trình bày kết quả bằng API và dashboard.

**Phạm vi tối thiểu:** 1 cửa hàng, 10–20 mặt hàng. Thử nghiệm ban đầu sử dụng **cửa hàng 1, mặt hàng 1–20**; nhóm cần thống nhất phạm vi chính thức trước khi đánh giá cuối.

## 2. Tình trạng triển khai

| Thành phần | Tình trạng / bằng chứng hiện có |
|---|---|
| Dữ liệu Kaggle | Đã đọc thành công `train.csv` (913.000 dòng, 4 cột) trên máy thành viên |
| Data Audit và EDA | Có các notebook `01_data_audit.ipynb`, `01_eda.ipynb`; cần thống nhất phiên bản chính |
| Chia dữ liệu theo thời gian | Đã thử nghiệm trên 1 cửa hàng, 20 mặt hàng trong `02_time_split.ipynb` |
| Baseline | Đã có kết quả Validation cho Last Value và Seasonal Naive, xem `docs/baseline_results.md` |
| LightGBM / ETS | Có cấu trúc file và notebook; **chưa xác nhận mô hình hoàn thiện / kết quả Test** |
| Mô phỏng tồn kho | Có cấu trúc module; cần kiểm tra logic, giả định và kết quả |
| Backend / Frontend | Có khung thư mục; trạng thái tính năng cần được xác minh bằng demo và test |

> Một file hoặc notebook có tên tương ứng **không có nghĩa chức năng đã hoàn thiện**. Chỉ đánh dấu hoàn thành khi có lệnh chạy, kết quả và kiểm thử tương ứng.

## 3. Dữ liệu

**Nguồn:** [Kaggle – Store Item Demand Forecasting Challenge](https://www.kaggle.com/competitions/demand-forecasting-kernels-only/data)

- `train.csv`: 913.000 bản ghi lịch sử, **10 cửa hàng × 50 mặt hàng**, từ **01/01/2013 đến 31/12/2017**.
- Các trường: `date` (ngày), `store` (mã cửa hàng), `item` (mã mặt hàng), `sales` (số lượng bán).
- `test.csv` của cuộc thi không chứa nhãn `sales`, **không dùng trực tiếp làm tập Test để tính MAE/WAPE**.
- Thí nghiệm ban đầu lọc cửa hàng 1 và mặt hàng 1–20, được **36.520 bản ghi**.
- **Không có tồn kho, đơn nhập hàng, lead time hay lịch sử thiếu hàng thực tế.** Các dữ liệu này được giả định hoặc tạo cho mô phỏng, phải ghi rõ trong báo cáo.

### Cách đặt dữ liệu

Tải `train.csv` từ Kaggle sau khi đọc/chấp nhận điều khoản cuộc thi (nếu được yêu cầu), rồi lưu tại:

```text
smartstock/data/raw_data/train.csv
```

**Không commit dữ liệu gốc hoặc dữ liệu đã xử lý lên GitHub.** Mỗi thành viên tự tải dữ liệu theo điều khoản sử dụng và xác nhận `.gitignore` trước khi commit.

## 4. Cài đặt nhanh trên Windows / VS Code

Yêu cầu: **Git, Python 3.11, VS Code** và extension **Python/Jupyter** nếu chạy notebook.

```powershell
git clone https://github.com/buiducthuan-hehe/SmartStock-Forecaster.git
cd SmartStock-Forecaster
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Nếu PowerShell chặn kích hoạt môi trường, có thể chạy trong Terminal hiện tại:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Kiểm tra dữ liệu đã đúng vị trí:

```powershell
Test-Path .\smartstock\data\raw_data\train.csv
python -c "import pandas as pd; d=pd.read_csv('smartstock/data/raw_data/train.csv'); print(d.shape); print(d.columns.tolist())"
```

Kết quả mong đợi: `True`, `(913000, 4)` và `['date', 'store', 'item', 'sales']`.

Chạy kiểm thử hiện có:

```powershell
python -m pytest -q
```

> Kết quả test phụ thuộc vào tình trạng mã nguồn hiện tại; lỗi test cần được xử lý, **không mặc định tất cả test đều pass**. Nếu thiếu thư viện, kiểm tra `requirements.txt` và môi trường Python đã chọn.

Xem thêm: [`docs/SETUP.md`](docs/SETUP.md) (hướng dẫn chi tiết; nhóm cần cập nhật khớp cấu trúc mới).

## 5. Quy trình xử lý và kiến trúc

```mermaid
flowchart TD
    A[Doanh số lịch sử từ Kaggle] --> B[Data Audit, Cleaning, EDA]
    B --> C[Chọn 1 cửa hàng / 10–20 mặt hàng]
    C --> D[Chia Train / Validation / Test theo thời gian]
    D --> E[Baseline: Last Value, Seasonal Naive]
    D --> F[LightGBM, ETS]
    E --> G[So sánh MAE và WAPE]
    F --> G
    G --> H[Dự báo nhu cầu 7 ngày]
    H --> I[Chính sách đặt hàng và mô phỏng tồn kho]
    I --> J[API / Dashboard / Báo cáo]
```

Các module trong `smartstock/` là mã nguồn dự kiến tái sử dụng; notebook dùng để khám phá/thử nghiệm. Khi phát triển, **tránh duy trì hai đường dẫn dữ liệu hoặc hai cách tính metric khác nhau**.

## 6. Cấu trúc thư mục chính

```text
SmartStock-Forecaster/
├── .github/workflows/       # CI / kiểm thử tự động
├── backend/                 # API (đang phát triển)
├── frontend/                # Dashboard (đang phát triển)
├── smartstock/
│   ├── config.py            # Tham số chung
│   ├── data/
│   │   ├── raw_data/        # train.csv ở máy cá nhân; không commit
│   │   ├── processed/       # Dữ liệu xử lý; không commit
│   │   ├── scripts/         # Collection, cleaning, EDA, features
│   │   └── ledger.py        # Sổ kho tối thiểu
│   ├── model/algorithms/    # Baseline, LightGBM, ETS
│   ├── simulation/          # Mô phỏng và đặt hàng
│   └── tests/               # Kiểm thử module
├── notebooks/               # Phân tích và thử nghiệm
├── docs/                    # Thiết kế, hướng dẫn, phân công
├── report/                  # Báo cáo, demo và kết quả
├── tests/                   # Kiểm thử cấp dự án (nếu có)
├── requirements.txt
└── README.md
```

## 7. Notebook và cách đánh giá

**Luồng notebook theo cấu trúc dự án:** `01_eda.ipynb` → `02_baseline.ipynb` → `03_modeling.ipynb` → `04_simulation.ipynb`, tùy trạng thái hoàn thiện của từng phần.

Ngoài ra hiện còn `01_data_audit.ipynb`, `02_time_split.ipynb`, `03_baseline.ipynb` từ các thử nghiệm ban đầu. Nhóm cần **đối chiếu và chốt phiên bản chính thức**, không coi chúng là hai pipeline độc lập cùng được dùng trong báo cáo.

**Phương án chia dữ liệu đã thử nghiệm** cho 20 mặt hàng:

| Tập | Thời gian | Số bản ghi |
|---|---|---:|
| Train | 01/01/2013–31/12/2016 | 29.220 |
| Validation | 01/01/2017–30/09/2017 | 5.460 |
| Test nội bộ | 01/10/2017–31/12/2017 | 1.840 |

- Dự báo **7 ngày** từ mỗi thời điểm gốc; đánh giá theo nhiều cửa sổ thời gian (*rolling-origin*).
- Chỉ sử dụng thông tin **đã có trước thời điểm dự báo** để tạo đặc trưng `lag`, `rolling` hoặc dự đoán các ngày tiếp theo.
- Chọn mô hình/tham số bằng **Validation**; giữ **Test** cho đánh giá cuối.
- Báo cáo **MAE** và **WAPE** trên cùng tập và cùng cửa sổ; WAPE không xác định nếu tổng `sales` thực tế bằng 0.
- Báo cáo bổ sung theo **mặt hàng**, **horizon 1–7** và giới hạn của dữ liệu.

### Baseline đã chạy trên Validation (thử nghiệm ban đầu)

| Phương pháp | MAE ↓ | WAPE ↓ |
|---|---:|---:|
| Last Value | 11,656 | 20,670% |
| Seasonal Naive | **8,521** | **15,111%** |

Kết quả này lấy từ notebook thử nghiệm đã thực hiện; **cần tái lập trên pipeline được nhóm chốt** trước khi dùng làm bảng kết quả chính thức. Chưa phải điểm Test và không phải bằng chứng hiệu quả tại doanh nghiệp.

Chi tiết: [`docs/baseline_results.md`](docs/baseline_results.md), [`docs/design/EVALUATION_DESIGN.md`](docs/design/EVALUATION_DESIGN.md).

## 8. Mô phỏng tồn kho và đề xuất bổ sung

Mô-đun nghiệp vụ tối thiểu gồm: tồn đầu kỳ, hàng đang về, giao dịch nhập–xuất, thời gian chờ hàng, tồn an toàn và quy tắc đề xuất lượng đặt. So sánh:

- **Chính sách đối chứng:** đặt khi tồn dưới ngưỡng cố định.
- **Chính sách dự báo:** đặt dựa trên nhu cầu dự báo, tồn kho và thời gian chờ hàng.

Hai chính sách phải chạy với **cùng chuỗi nhu cầu, tồn ban đầu, thời gian giao hàng và quy tắc mô phỏng**. Các KPI gồm tỷ lệ thiếu hàng, tồn bình quân, số lần đặt và (nếu có giả định chi phí) tổng chi phí.

Tài liệu: [`docs/design/SIMULATION_ASSUMPTIONS.md`](docs/design/SIMULATION_ASSUMPTIONS.md), [`docs/algorithms/inventory_policy.md`](docs/algorithms/inventory_policy.md).

## 9. Phân công nhóm (6 thành viên)

| Vai trò | Phụ trách chính |
|---|---|
| A | Dữ liệu, Data Cleaning, EDA, chia tập |
| B | Baseline, MAE/WAPE, thiết kế đánh giá |
| C | LightGBM, ETS và dự báo 7 ngày |
| D | Mô phỏng tồn kho, chính sách đặt hàng, KPI |
| E | Backend, API, sổ kho tối thiểu |
| F | Frontend, kiểm thử tích hợp, tài liệu và demo |

Tên thành viên và phạm vi trách nhiệm cụ thể được chốt trong [`docs/TEAM_PLAN.md`](docs/TEAM_PLAN.md). **Phân công đề xuất không đồng nghĩa công việc đã hoàn thành.**

## 10. Tài liệu liên quan

- [Hướng dẫn cài đặt](docs/SETUP.md)
- [Phân công nhóm](docs/TEAM_PLAN.md)
- [Ghi chú dữ liệu](docs/design/DATA_NOTES.md)
- [Thiết kế giao diện giữa các module](docs/design/INTERFACES.md)
- [Bản nháp API](docs/design/API_DRAFT.md)
- [Thiết kế đánh giá](docs/design/EVALUATION_DESIGN.md)
- [Giả định mô phỏng](docs/design/SIMULATION_ASSUMPTIONS.md)
- [Kết quả baseline](docs/baseline_results.md)

## 11. Giới hạn và nguyên tắc minh bạch

- Dữ liệu nguồn thể hiện **doanh số**, có thể khác nhu cầu thực nếu từng xảy ra hết hàng.
- Không có tồn kho thực tế; kết luận về thiếu hàng/tồn bình quân chỉ áp dụng cho **kịch bản mô phỏng**.
- Không công bố tỷ lệ cải thiện khi chưa có kết quả đo trên cùng quy trình đối chứng.
- Không đưa file dữ liệu Kaggle, thông tin đăng nhập hoặc file `.env` lên GitHub.
- Các tính năng đang phát triển phải được ghi rõ trạng thái thay vì mô tả là đã hoàn thành.

---

**Nguồn dữ liệu:** [Store Item Demand Forecasting Challenge — Kaggle](https://www.kaggle.com/competitions/demand-forecasting-kernels-only).  
**Mục tiêu bàn giao:** mã nguồn, cách tái lập thí nghiệm, bảng đánh giá, demo đề xuất đặt hàng và báo cáo giới hạn thực nghiệm.

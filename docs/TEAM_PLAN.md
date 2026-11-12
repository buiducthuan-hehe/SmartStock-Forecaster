# PHÂN CÔNG NHÓM – SMARTSTOCK-FORECASTER

> Đồ án Smart Logistics: **Dự báo nhu cầu bán hàng theo ngày trong 7 ngày tới và đề xuất bổ sung hàng cho một điểm bán**.  
> **Số thành viên dự kiến:** 6 (ký hiệu A–F). Điền tên và tài khoản GitHub sau khi nhóm thống nhất.  
> **Trạng thái tài liệu:** Kế hoạch đề xuất – chưa coi các ô công việc là đã hoàn thành khi chưa có bằng chứng.

## 1. Mục tiêu và phạm vi chung

- Dùng dữ liệu **Store Item Demand Forecasting Challenge** (Kaggle), `train.csv` chứa các trường `date`, `store`, `item`, `sales`.
- Bản tối thiểu: **1 cửa hàng, 10–20 mặt hàng**, dự báo **7 ngày**. Phương án thực nghiệm ban đầu đã thử: cửa hàng 1, mặt hàng 1–20; nhóm cần chốt chính thức.
- So sánh **Last Value**, **Seasonal Naive**, **LightGBM**, **ETS** theo cùng quy trình dự báo và đánh giá.
- Tách **Train / Validation / Test theo thời gian**, dự báo rolling-origin; chỉ chọn mô hình bằng Validation, giữ Test cho đánh giá cuối.
- Dữ liệu Kaggle là **doanh số**, không có tồn kho thực; nhập–xuất, lead time và tồn an toàn là **mô phỏng có ghi rõ giả định**.
- Sản phẩm tối thiểu: pipeline dữ liệu → dự báo → đề xuất đặt hàng → mô phỏng đối chứng → API → dashboard → kiểm thử và báo cáo.

## 2. Bảng phân công 6 thành viên

| Ký hiệu | Thành viên / GitHub | Vai trò chính | File / khu vực phụ trách | Đầu ra phải bàn giao |
|---|---|---|---|---|
| **A** | _Điền tên / @username_ | **Dữ liệu & tiền xử lý** | `smartstock/data/scripts/`, `smartstock/config.py` (phối hợp), `notebooks/01_*`, `docs/design/DATA_NOTES.md` | Pipeline đọc, kiểm tra, lọc và chia dữ liệu; báo cáo chất lượng; data contract |
| **B** | _Điền tên / @username_ | **Baseline & đánh giá** | `smartstock/model/algorithms/baselines.py`, notebook baseline, `smartstock/tests/test_metrics.py`, tài liệu đánh giá | 2 baseline 7 ngày, MAE/WAPE, backtest theo horizon và mặt hàng, bảng so sánh |
| **C** | _Điền tên / @username_ | **Mô hình dự báo** | `smartstock/model/algorithms/lightgbm_model.py`, `ets_model.py`, notebook modeling | LightGBM + ETS, mã huấn luyện/dự đoán, tham số, kết quả Validation, phân tích lỗi |
| **D** | _Điền tên / @username_ | **Mô phỏng tồn kho & đặt hàng** | `smartstock/simulation/`, `docs/algorithms/inventory_policy.md`, `docs/design/SIMULATION_ASSUMPTIONS.md` | Chính sách nhập hàng, mô phỏng đối chứng, KPI thiếu hàng/tồn bình quân/số đơn |
| **E** | _Điền tên / @username_ | **Backend & sổ kho tối thiểu** | `backend/`, `smartstock/data/ledger.py`, `docs/design/API_DRAFT.md`, `docs/design/INTERFACES.md` | API dự báo, API nhập–xuất, idempotency/chống giao dịch trùng, kiểm thử API |
| **F** | _Điền tên / @username_ | **Frontend, tích hợp, QA & báo cáo** | `frontend/`, `smartstock/tests/` (phối hợp), `report/`, `README.md`, `docs/SETUP.md` | Dashboard demo, quy trình chạy lại, kiểm thử tích hợp, slide/báo cáo/video demo |

**Điều phối nhóm:** Nhóm chọn 1 trong 6 thành viên làm đầu mối ghép nhánh, sắp lịch review và quản lý mốc bàn giao; vai trò này không thay thế phần chuyên môn của người đó. **Chưa gán tên khi nhóm chưa chốt.**

## 3. Checklist nghiệm thu theo vai trò

### A – Dữ liệu & tiền xử lý
- [ ] Ghi nguồn dữ liệu, link Kaggle, điều khoản sử dụng và cách tải vào `docs/design/DATA_NOTES.md`.
- [ ] Kiểm tra schema, kiểu dữ liệu ngày, null, trùng khóa `(date, store, item)`, số lượng âm, ngày thiếu và giá trị 0.
- [ ] Thống nhất **một** đường dẫn đầu vào với `smartstock/config.py`; tránh duy trì song song `data/raw` và `smartstock/data/raw_data` không có quy ước.
- [ ] Chốt cửa hàng và danh sách 10–20 mặt hàng **trước** khi xem kết quả Test.
- [ ] Xây hàm đọc và làm sạch có thể chạy lại; không xóa dữ liệu hợp lệ tùy tiện.
- [ ] Chia tập theo thời gian, xuất metadata/config đủ để B và C dùng cùng tập dữ liệu.
- [ ] Viết test cho dữ liệu thiếu cột, khóa trùng, ngày thiếu, dữ liệu âm.
- [ ] Bàn giao lệnh chạy + thông số số dòng trước/sau; **không commit CSV gốc hoặc dữ liệu xử lý**.

### B – Baseline & đánh giá
- [ ] Hoàn thiện Last Value và Seasonal Naive, dự báo từ **một mốc thời gian** cho cả 7 ngày.
- [ ] Viết hàm backtest 7 ngày với rolling-origin; mọi dự báo chỉ nhìn thấy lịch sử có ở thời điểm ra dự báo.
- [ ] Viết và test MAE, WAPE; xử lý trường hợp mẫu số WAPE bằng 0.
- [ ] Báo cáo lỗi theo từng `item`, `horizon` và toàn bộ Validation.
- [ ] Đối chiếu notebook baseline cũ/mới, giữ một phiên bản kết quả được nhóm công nhận.
- [ ] Bàn giao bảng kết quả chuẩn và cách tái lập; **không chạy Test để chọn mô hình**.

### C – LightGBM & ETS
- [ ] Thống nhất giao diện đầu vào/đầu ra với A, B và E.
- [ ] Xây feature lịch, lag, rolling theo nguyên tắc không dùng doanh số sau mốc dự báo.
- [ ] Huấn luyện LightGBM và ETS trên dữ liệu phù hợp; ghi seed, phiên bản thư viện, cấu hình.
- [ ] Chọn tham số/mô hình dựa vào Validation, so sánh công bằng với baseline B trên cùng cửa sổ 7 ngày.
- [ ] Lưu cách load model và `predict_7days()` hoặc API tương đương được thống nhất.
- [ ] Có phân tích lỗi theo sản phẩm và horizon; không khẳng định AI tốt hơn nếu số liệu không ủng hộ.

### D – Mô phỏng tồn kho
- [ ] Công khai giả định: tồn đầu kỳ, ngày nhận hàng, lead time, tồn an toàn, cách tính thiếu hàng.
- [ ] Xác định rõ trình tự sự kiện mỗi ngày: hàng đến → kiểm tra/đặt hàng → đáp ứng nhu cầu → cập nhật tồn (hoặc quy ước khác, nhưng nhất quán).
- [ ] Xây chính sách đặt hàng theo ngưỡng cố định và chính sách dựa trên dự báo.
- [ ] Chạy hai chính sách trên cùng chuỗi nhu cầu và cùng điều kiện ban đầu.
- [ ] Đo tỷ lệ thiếu hàng, tồn trung bình, số đơn; có thể mở rộng chi phí khi giả định rõ.
- [ ] Test không tồn âm, không nhận hàng trước lead time, không cộng nhận hàng hai lần.
- [ ] Ghi rõ kết quả chỉ thuộc **mô phỏng**, không phải hiệu quả thực tế doanh nghiệp.

### E – Backend & sổ kho
- [ ] Chốt `docs/design/INTERFACES.md` và `API_DRAFT.md` với C, D, F trước khi làm UI thật.
- [ ] Thiết kế API lấy dự báo 7 ngày, số tồn, đề xuất đặt hàng, lịch sử nhập–xuất.
- [ ] Có schema rõ các trường tối thiểu: `item_id`, `forecast_date`, `predicted_sales`, `as_of_date`, `model_version`.
- [ ] Sổ kho kiểm tra số lượng hợp lệ, không xuất vượt tồn (theo chính sách đã chọn), chống ghi trùng bằng mã giao dịch.
- [ ] Có test chức năng và lỗi đầu vào; tài liệu cách khởi động backend.

### F – Frontend, QA & báo cáo
- [ ] Thiết kế dashboard: chọn mặt hàng, biểu đồ lịch sử và dự báo 7 ngày, tồn hiện tại, lượng đề xuất nhập, so sánh các mô hình.
- [ ] Hiển thị rõ nhãn **dữ liệu doanh số thực / tồn kho mô phỏng**, tên mô hình và thời điểm dự báo.
- [ ] Có xử lý trạng thái loading, lỗi API, thiếu dữ liệu, không có dự báo.
- [ ] Phối hợp chạy `python -m pytest -q` và kiểm tra CI `.github/workflows/tests.yml`.
- [ ] Bảo đảm người mới đọc `docs/SETUP.md` có thể cài và demo từ đầu.
- [ ] Chuẩn bị báo cáo, slide, biểu đồ, video demo; minh bạch phần nào là baseline, ML và mô phỏng.

## 4. Giao diện bàn giao giữa các vai trò

| Bên giao → bên nhận | Nội dung phải thống nhất | Điều kiện chấp nhận |
|---|---|---|
| A → B/C | Schema dữ liệu sạch, `store`, `item`, `date`, `sales`, quy tắc Train/Val/Test | Đọc được, đủ khóa, không trùng thời gian |
| B → C | Hàm MAE/WAPE, mốc rolling-origin, baseline | Cùng cửa sổ, cùng horizon, cùng tập Validation |
| C → D/E | Dự báo 7 ngày từng mặt hàng và metadata | Không có ngày trùng, không có dự báo âm không xử lý |
| D → E/F | Lượng đề xuất nhập, tồn hiện tại và giả định | Có giải thích được vì sao ra lượng đặt |
| E → F | API contract, ví dụ request/response | UI gọi được bằng dữ liệu mẫu trước khi có model thật |
| F → cả nhóm | Demo và báo cáo tích hợp | Chạy được theo README/SETUP; có minh chứng test |

## 5. Tiến độ 8 tuần (tính từ tuần nhóm chính thức khởi động)

| Tuần | Trọng tâm | Chủ trì | Kết quả kiểm tra |
|---|---|---|---|
| **1** | Chốt scope, dữ liệu, giả định và contracts | A + B + D + E, cả nhóm duyệt | `DATA_NOTES`, `INTERFACES`, kế hoạch thống nhất |
| **2** | Pipeline dữ liệu, EDA, test dữ liệu; khung API/UI | A; E + F song song | Đọc và làm sạch tái lập được; mock API chạy |
| **3** | Baseline + thiết kế backtest; bắt đầu model | B + C | Có MAE/WAPE baseline trên Validation |
| **4** | LightGBM, ETS; mô phỏng tồn kho; sổ kho | C + D + E | Model và mô phỏng chạy độc lập |
| **5** | Tích hợp model → API → dashboard → đặt hàng | C + D + E + F | Demo xuyên suốt một mặt hàng |
| **6** | Kiểm thử tình huống lỗi và sửa integration | F điều phối QA, mọi vai trò sửa phần mình | Test report, demo ổn định |
| **7** | Chốt mô hình, đánh giá Test một lần, đối chứng mô phỏng | B + C + D | Bảng kết quả chính thức và phân tích giới hạn |
| **8** | Hoàn tất tài liệu, slide, rehearsal, bàn giao | F + cả nhóm | README, demo, báo cáo, mã nguồn và hướng dẫn |

## 6. Quy định GitHub & nghiệm thu PR

- Mỗi người làm nhánh riêng, ví dụ `feature/data-pipeline`, `feature/baseline-evaluation`, `feature/forecast-models`, `feature/inventory-simulation`, `feature/backend-ledger`, `feature/frontend-dashboard`.
- Mỗi PR ghi **mục tiêu**, **file thay đổi**, **cách chạy**, **bằng chứng kiểm thử**, **rủi ro/còn thiếu**.
- Trước khi mở PR: chạy test liên quan, kiểm tra `git status`, `git diff --cached`, tránh đẩy file dữ liệu và credentials.
- Không tự sửa file thuộc trách nhiệm người khác mà không thông báo; thay đổi chung `config.py`, interfaces hoặc đường dẫn dữ liệu cần nhóm thống nhất.
- Ít nhất **1 thành viên khác review PR**; nhóm quyết định người có quyền merge.
- Những nhánh tái cấu trúc hiện có (ví dụ `feature/restructure`) phải được kiểm tra nội dung và thảo luận trước khi merge, không coi việc Git báo “no conflicts” là đã qua kiểm thử.
- Git chỉ lưu code, test, cấu hình, báo cáo, mẫu dữ liệu được phép chia sẻ; không push `train.csv`/CSV gốc, `.env`, `venv/` hay file chứa khóa.

**Mẫu mô tả PR:**

```md
## Mục tiêu
- ...

## File đã thay đổi
- ...

## Cách kiểm tra
- Lệnh: ...
- Kết quả: ...

## Checklist
- [ ] Không có rò rỉ dữ liệu tương lai
- [ ] Test liên quan đạt
- [ ] Không commit CSV gốc / thông tin bí mật
- [ ] Đã cập nhật tài liệu giao diện nếu có thay đổi

## Phụ thuộc / việc còn lại
- ...
```

## 7. Quyết định cần chốt ở cuộc họp nhóm đầu tiên

- [ ] Điền tên/tài khoản GitHub cho A–F, chỉ định người điều phối và quyền merge.
- [ ] Xác nhận **1 cửa hàng, 20 mặt hàng** hoặc chọn tập khác theo lý do nghiệp vụ.
- [ ] Chốt **một đường dẫn dữ liệu** trong `smartstock/config.py` và cập nhật `docs/SETUP.md` cho đúng với cấu trúc hiện tại.
- [ ] Thống nhất train/validation/test theo thời gian và cách backtest 7 ngày.
- [ ] Chốt cách tính lead time, tồn an toàn và KPI mô phỏng.
- [ ] Phân công người phụ trách review mỗi PR; thống nhất lịch cập nhật tiến độ hàng tuần.

> **Lưu ý cuối:** Đây là kế hoạch công việc, **không phải biên bản xác nhận ai đã hoàn thành**. Chỉ tích ô `[x]` sau khi PR/code/kết quả đã được kiểm tra.

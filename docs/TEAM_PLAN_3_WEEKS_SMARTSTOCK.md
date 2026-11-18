# KẾ HOẠCH 3 TUẦN CUỐI — SMARTSTOCK-FORECASTER

**Thời gian đề xuất:** 19/11/2026 – 09/12/2026. Nếu hạn nộp khác, dịch lịch tương ứng.  
**Nhóm:** 6 thành viên A–F.  
**Đề tài:** Dự báo nhu cầu bán hàng 7 ngày và hỗ trợ quyết định bổ sung hàng cho một điểm bán.

> **Trạng thái lúc lập kế hoạch:** A đã hoàn thành phần kỹ thuật A1–A6: Data Collection, Cleaning, Selection, Time Split, Feature Engineering và Integration Testing. A6 chạy đạt và kiểm tra tái lập SHA256 trên máy A. **Việc PR đã merge và B/C tự chạy lại thành công vẫn cần xác nhận**. Trạng thái B–F bên dưới là *nhiệm vụ được giao*, không phải khẳng định đã hoàn tất.

## 1. Mục tiêu và giới hạn bắt buộc

- Phạm vi dùng để nộp: **Store 1, Item 1–20**, dự báo **7 ngày**; nhóm xác nhận chính thức trước khi làm đánh giá cuối.
- Dùng dữ liệu Kaggle `train.csv` có `date`, `store`, `item`, `sales`. Không có số tồn kho thực tế, lead time hay lịch sử đặt hàng; phần kho phải ghi rõ là **mô phỏng**.
- Dữ liệu đã thử: 36.520 dòng sau lọc; Train 2013–2016: 29.220; Validation 01–09/2017: 5.460; Test 10–12/2017: 1.840. Giữ Test cho đánh giá cuối sau khi chốt mô hình bằng Validation.
- Hai baseline **Last Value** và **Seasonal Naive**; mô hình dự báo **LightGBM**, **ETS**; cùng đánh giá rolling-origin 7 ngày bằng **MAE/WAPE**.
- Sản phẩm tối thiểu: pipeline dữ liệu → mô hình 7 ngày → mô phỏng/đề xuất nhập → API và sổ kho tối thiểu → dashboard → kiểm thử, báo cáo, slide.
- Ưu tiên **demo chạy ổn định** hơn việc thêm chức năng lớn.

## 2. Phân công 6 người

| Người | Vai trò | Công việc trọng tâm 3 tuần cuối | Sản phẩm phải bàn giao |
|---|---|---|---|
| **A** | Dữ liệu & tiền xử lý | Không làm lại A1–A6; xác nhận PR/merge, hỗ trợ B/C chạy pipeline, kiểm tra leakage và schema, viết phần dữ liệu của báo cáo | `docs/ROLE_A_HANDOFF.md`, kết quả chạy lại và test, bảng mô tả dữ liệu/split |
| **B** | Baseline & đánh giá | Hoàn thiện Last Value, Seasonal Naive, backtesting 7 ngày, MAE/WAPE theo item/horizon; chuẩn hóa benchmark | `baselines.py`, metrics/backtest, tests, bảng so sánh Validation |
| **C** | Mô hình dự báo | Xây LightGBM, ETS; đánh giá trên cùng cửa sổ với B; xuất dự báo 7 ngày và metadata; xử lý leakage | `lightgbm_model.py`, `ets_model.py`, hàm train/predict, kết quả Validation và mô hình được chọn |
| **D** | Mô phỏng tồn kho | Chốt giả định (tồn đầu, lead time, tồn an toàn), so sánh chính sách đặt hàng cố định và theo dự báo; đo KPI | `smartstock/simulation/`, tests, báo cáo tỷ lệ thiếu hàng/tồn bình quân/số đơn |
| **E** | Sổ kho tối thiểu & backend | Ledger nhập/xuất, kiểm tra số lượng, mã giao dịch chống trùng; API cho dự báo, tồn kho, đặt hàng | `smartstock/data/ledger.py`, `backend/`, tài liệu API, tests |
| **F** | Frontend, tích hợp, QA & báo cáo | Dashboard xem lịch sử, dự báo 7 ngày, tồn mô phỏng, lượng đề xuất nhập; nối API, kiểm thử hệ thống, báo cáo/slide | `frontend/`, demo, `README.md`, `docs/SETUP.md`, checklist QA, slide/báo cáo |

**Điều phối:** Chọn một người cập nhật trạng thái/PR hằng ngày (A có thể phụ trách nếu nhóm đồng ý). Người điều phối **không làm thay** nhiệm vụ B–F.

## 3. TUẦN 1 — 19/11 đến 25/11: Chốt module riêng và hợp đồng giao tiếp

| Người | Công việc | Điều kiện hoàn thành ngày 25/11 |
|---|---|---|
| A | Kiểm tra PR dữ liệu (trước đây là #4) đã review/merge chưa; giúp B/C cài, tải Kaggle, chạy A1–A6; thống nhất tên cột, split và ý nghĩa các feature | B/C chạy lại pipeline; tài liệu dữ liệu khớp code |
| B | Đối chiếu notebook baseline cũ, đưa code vào module; tính MAE/WAPE, rolling-origin 7 ngày; test hàm metrics | Có kết quả baseline Validation và tests, không còn phụ thuộc thao tác thủ công |
| C | Huấn luyện thử LightGBM; triển khai ETS; kiểm tra đặc trưng ở `origin_date`; lưu seed/tham số | Có dự báo thử và kết quả Validation đầu tiên |
| D | Viết mô phỏng 2 chính sách bằng dữ liệu mẫu; xác định trình tự hàng về/đặt hàng/bán; test tồn kho | Module mô phỏng chạy độc lập, giả định được ghi lại |
| E | Thống nhất JSON API với C/D/F; hoàn thiện ledger, API mock, tests nhập/xuất và chống trùng | API trả JSON mẫu và ledger chạy được |
| F | Làm giao diện mẫu bằng JSON mock; khung báo cáo + slide; rà soát setup | UI chọn item, xem biểu đồ/tồn/đặt hàng bằng mock |

**Mốc 25/11:** Khóa contract dữ liệu/API, nhận PR từng module. Không tự đổi schema sau mốc này nếu chưa thống nhất.

## 4. TUẦN 2 — 26/11 đến 02/12: Tích hợp thành một bản demo

| Người | Công việc | Điều kiện hoàn thành ngày 02/12 |
|---|---|---|
| A | Review việc sử dụng data/feature, tránh leakage, hỗ trợ debug tích hợp, viết phần data/EDA báo cáo | Không có lỗi dữ liệu nghiêm trọng; pipeline tái lập được |
| B | Đóng gói chung cách đánh giá, xuất benchmark cho C, so sánh theo item/horizon | B và C dùng đúng cùng origin, horizon, metric và Validation |
| C | Chốt phiên bản chạy được của LightGBM/ETS; cung cấp đầu ra dự báo 7 ngày cho D/E | Mỗi mặt hàng, mỗi mốc dự báo có đúng 7 ngày, metadata đầy đủ |
| D | Chạy hai chính sách tồn kho trên cùng chuỗi nhu cầu, tích hợp kết quả dự báo C; xuất KPI | Có bảng stockout rate, average inventory, order count với giả định rõ ràng |
| E | Nối C/D vào API thật, xử lý input sai và dữ liệu thiếu; test endpoints | API dự báo, tồn mô phỏng, đề xuất nhập chạy được |
| F | Kết nối UI với API thật; hiển thị lỗi/loading, chụp bằng chứng demo, bắt đầu tổng hợp báo cáo | Demo hoàn chỉnh luồng chọn item → dự báo → đề xuất nhập |

**Mốc 02/12:** Bắt buộc có **demo end-to-end đầu tiên**. Nếu chưa đạt, cắt bớt trang/tính năng phụ, ưu tiên một luồng chính chạy ổn định.

## 5. TUẦN 3 — 03/12 đến 09/12: QA, báo cáo và tổng duyệt

| Người | Công việc | Điều kiện hoàn thành ngày 09/12 |
|---|---|---|
| A | Kiểm tra lại pipeline và docs; hỗ trợ vấn đáp về data, split, leakage | Tài liệu data và bằng chứng kiểm thử cuối |
| B | Chốt bảng MAE/WAPE, phân tích lỗi; sau khi đóng mô hình, thực hiện đánh giá Test cuối một lần với C | Bảng metric và giải thích kết quả nhất quán |
| C | Khóa mô hình/phiên bản, Test cuối, phân tích điểm mạnh/yếu; không tuning theo Test | Có model/predict dễ chạy lại, kết quả báo cáo đúng thực tế |
| D | Kiểm tra mô phỏng, giả định, đồ thị KPI và các trường hợp thiếu hàng | So sánh 2 chính sách và giới hạn mô phỏng rõ ràng |
| E | Kiểm thử ledger, API, giao dịch trùng, không đủ tồn, trường hợp input sai; hoàn tất câu lệnh khởi động | Backend ổn định cho buổi demo |
| F | QA end-to-end, sửa UI, cập nhật README/SETUP, hoàn thành báo cáo, slide, demo; tổ chức 2 buổi tổng duyệt | Demo và tài liệu chạy lại được trên máy khác |

**06/12: Feature freeze** — dừng thêm chức năng, tập trung sửa lỗi, báo cáo, slide, chuẩn bị vấn đáp.  
**09/12: Chốt bản nộp** — thống nhất commit/tag cuối, lưu log test, ảnh minh chứng và video demo (nếu cần).

## 6. Giao diện bàn giao giữa các vai trò

| Bên giao → bên nhận | Dữ liệu/đầu ra | Quy tắc phải thống nhất |
|---|---|---|
| **A → B/C** | `date, store, item, sales`, Train/Val/Test và features | Chia theo thời gian; không dùng dữ liệu tương lai; CSV sinh trên máy riêng, không commit |
| **B → C** | Hàm MAE/WAPE, mốc rolling-origin, bảng baseline | Cùng item, origin, horizon 1–7, cùng Validation; WAPE mẫu số 0 được xử lý rõ |
| **C → D/E** | Dự báo 7 ngày: `store`, `item`, `origin_date`, `target_date`, `horizon`, `predicted_sales`, `model_name` | Mỗi item/origin có đúng 7 ngày; dự báo âm phải có quy tắc xử lý |
| **D → E/F** | `current_stock`, `recommended_order_qty`, `reorder_point`, giả định và KPI | Số kho là **mô phỏng**, không phải doanh nghiệp thực |
| **E → F** | API JSON và ví dụ request/response | Dùng mock trước, rồi thay bằng output thật; có thông báo lỗi/không dữ liệu |
| **F → Nhóm** | Demo, README/SETUP, kiểm thử, báo cáo, slide | Thành viên khác có thể làm theo hướng dẫn để tái hiện demo |

**Lưu ý cho B/C:** Trong feature A5, các biến lag phải dựa vào lịch sử có sẵn tại `origin_date`. Khi dự báo đồng thời 7 ngày, không sử dụng doanh số thực ngày 1 để dự báo ngày 2 của cùng một lượt dự báo.

## 7. Quy định làm việc và GitHub

- Mỗi người dùng nhánh riêng: `feature/b-baseline`, `feature/c-models`, `feature/d-inventory`, `feature/e-ledger-api`, `feature/f-frontend-qa`.
- Các PR phải có người review, hướng dẫn chạy và kết quả test; không push thẳng vào `main`.
- A kiểm tra PR code dữ liệu đã merge trước khi B/C phụ thuộc vào `main`.
- Mỗi tối báo 4 thông tin: **Đã làm / Đang vướng / Việc ngày mai / Link PR hoặc kết quả chạy** (10–15 phút).
- Không commit `train.csv`, file `.csv/.json` được sinh trong `smartstock/data/processed/`, mật khẩu hoặc token.
- Test dữ liệu thời gian 10–12/2017 chỉ dùng cho đánh giá cuối, không chọn mô hình hoặc tuning dựa trên Test.

## 8. Checklist nghiệm thu cả nhóm

- [ ] A: PR dữ liệu đã review/merge; B hoặc C tự chạy lại pipeline thành công; bàn giao tài liệu dữ liệu.
- [ ] B: Last Value, Seasonal Naive, MAE/WAPE, rolling backtest, tests và bảng kết quả.
- [ ] C: LightGBM chạy được, ETS được hoàn thiện hoặc ghi rõ giới hạn; so sánh công bằng với B.
- [ ] D: 2 chính sách tồn kho, giả định rõ ràng, có KPI và tests.
- [ ] E: Ledger có kiểm tra giao dịch và API tích hợp với C/D, có tests.
- [ ] F: Dashboard dùng API thật, kiểm thử tích hợp, README/SETUP, báo cáo và slide.
- [ ] Toàn nhóm: `python -m pytest -q` và CI đạt hoặc các lỗi còn tồn tại được giải thích, không ngăn demo.
- [ ] Toàn nhóm: Không có CSV/JSON dữ liệu Kaggle bị commit.
- [ ] Toàn nhóm: Đánh giá Test chỉ sau khi chốt mô hình; kết quả được báo cáo trung thực.
- [ ] Toàn nhóm: Demo chạy được trên máy khác bằng hướng dẫn nộp kèm.

## 9. Nếu trễ tiến độ — ưu tiên theo mức độ

- **P0 (bắt buộc):** Baseline; **ít nhất 1 mô hình dự báo**; mô phỏng tối thiểu; API; dashboard đơn giản; kiểm thử; báo cáo.
- **P1 (nên hoàn thiện):** ETS đầy đủ, phân tích theo horizon/item, kiểm thử và biểu đồ KPI chi tiết.
- **P2 (chỉ làm nếu dư thời gian):** Làm đẹp UI, thêm nhiều chính sách tồn kho, tính năng phụ.

Nếu một phần P1/P2 chưa làm kịp, báo cáo **nói đúng mức độ đã hoàn thành**, không trình bày như sản phẩm đã có.

---

**Kết luận:** Vai trò A đã hoàn thành phần kỹ thuật dữ liệu và chuyển sang hỗ trợ/kiểm soát tích hợp. B/C tạo ra mô hình và kết quả đánh giá; D biến dự báo thành quyết định tồn kho mô phỏng; E cung cấp API và sổ kho; F tích hợp thành demo và chịu trách nhiệm điều phối QA, tài liệu nộp. Cả nhóm cùng kiểm tra chất lượng kết quả cuối.

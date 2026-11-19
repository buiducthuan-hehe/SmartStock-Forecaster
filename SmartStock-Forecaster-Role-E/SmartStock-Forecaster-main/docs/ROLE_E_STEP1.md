# SMARTSTOCK-FORECASTER — ROLE E STEP 1: BACKEND & SỔ KHO TỐI THIỂU

> Tài liệu kỹ thuật và bàn giao của thành viên **E – Backend & sổ kho tối thiểu**. Phạm vi thực hiện bám theo `docs/TEAM_PLAN.md`: API dự báo 7 ngày, API tồn kho, giao dịch nhập–xuất, chống ghi trùng và kiểm thử API.
>
> **Trạng thái:** Đã triển khai backend mock và SQLite ledger trong bản làm việc này. JSON contract dưới đây là **đề xuất để C/D/F xác nhận**, chưa tuyên bố đã được cả nhóm khóa. Tích hợp mô hình dự báo thực tế chỉ hoàn tất sau khi C xuất file dự báo đúng schema và nhóm chạy kiểm thử tích hợp.
>
> **Phạm vi dữ liệu:** Tồn kho và giao dịch là dữ liệu mô phỏng/nhập bởi người dùng. Kaggle `train.csv` chỉ có doanh số, không có tồn kho thực.

## 1. Mục đích và giới hạn

**E chịu trách nhiệm theo kế hoạch tuần 1 (19/11–25/11):** Thống nhất JSON API với C/D/F; hoàn thiện ledger; tạo API mock trả JSON; kiểm thử nhập, xuất và chống giao dịch trùng. Các endpoint đề xuất gồm dự báo, tồn kho, giao dịch và đề xuất đặt hàng để F có thể tích hợp.

**E không chịu trách nhiệm:** Thu thập/làm sạch dữ liệu Kaggle (A), chọn/huấn luyện mô hình dự báo (B/C), quyết định chính sách mô phỏng cuối cùng (D), xây dashboard (F), xác thực người dùng hoặc triển khai production.

## 2. Các file phụ trách và vai trò

| File | Chức năng | Bằng chứng bàn giao |
|---|---|---|
| `smartstock/data/ledger.py` | SQLite ledger; nhập `IN`, xuất `OUT`; tính tồn; chống trùng; transaction atomic; chặn tồn âm | `tests/test_ledger.py` |
| `smartstock/ledger/ledger.py` | Re-export để giữ tương thích với import path cũ | Import smoke test |
| `backend/api.py` | FastAPI routes `/health`, `/forecast`, `/inventory`, `/transactions`, `/order-suggestion` | `tests/test_backend_api.py`; Swagger `/docs` |
| `backend/services.py` | Đọc forecast CSV của C; nếu chưa có file thì trả JSON mock có nhãn `is_mock=true`; chế độ `csv` bắt buộc dùng file thật | API forecast tests |
| `docs/design/API_DRAFT.md` | Request/response, status code, công thức order suggestion | Tài liệu API |
| `docs/design/INTERFACES.md` | Hợp đồng dữ liệu A/B/C/D/E | Data contract |
| `tests/test_ledger.py` | Test nhập/xuất, idempotency, conflict, tồn âm, quantity không hợp lệ | pytest |
| `tests/test_backend_api.py` | Test API health, transaction, forecast CSV/mock, order suggestion và lỗi khi bắt buộc CSV nhưng file thiếu | pytest + FastAPI TestClient |

## 3. Cài đặt và chạy trên Windows / VS Code

Mở PowerShell Terminal tại thư mục gốc repository (cùng cấp `requirements.txt`):

```powershell
# Tạo và kích hoạt môi trường ảo (nếu chưa có)
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Cài dependency
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Khởi động API
python -m uvicorn backend.api:app --reload
```

Mở `http://127.0.0.1:8000/docs` để thử API bằng Swagger. Health check: `http://127.0.0.1:8000/health`.

Nếu PowerShell chặn kích hoạt môi trường ảo, chạy `Set-ExecutionPolicy -Scope Process Bypass` trong terminal hiện tại rồi kích hoạt lại. Nếu đã có `venv`/`.venv`, không cần tạo môi trường thứ hai.

## 4. Hợp đồng API (bản đề xuất để C/D/F xác nhận)

| Method | Endpoint | Ý nghĩa |
|---|---|---|
| GET | `/health` | Kiểm tra backend |
| GET | `/forecast?item_id=1&days=7` | Lấy 1–7 ngày dự báo |
| GET | `/inventory?item_id=1` | Lấy tồn một mặt hàng; bỏ tham số để lấy tất cả |
| GET | `/transactions?item_id=1&limit=100` | Lịch sử nhập/xuất |
| POST | `/transactions` | Ghi giao dịch `IN`/`OUT` |
| GET | `/order-suggestion?item_id=1&lead_time_days=2&safety_stock=0` | Tính lượng đặt baseline |

Ví dụ POST nhập 20 đơn vị:

```json
{
  "transaction_id": "receipt-2026-0001",
  "item_id": 1,
  "transaction_type": "IN",
  "quantity": 20,
  "note": "Nhập hàng demo"
}
```

Để xuất kho, đổi `transaction_type` thành `OUT` và cung cấp `transaction_id` mới. Không được dùng lại ID của giao dịch khác.

`GET /forecast` trả JSON có `item_id`, `days`, `source`, `is_mock`, `forecast`. Khi chưa có file của C, hệ thống dùng dữ liệu demo có `source="mock"`, `is_mock=true`; F phải hiển thị đây là dữ liệu mẫu. Khi dùng CSV thật, API trả `source="csv"`, `is_mock=false`.

## 5. Cơ chế sổ kho và chống giao dịch trùng

- SQLite lưu từng giao dịch; tồn hiện tại = tổng số lượng `IN` trừ tổng số lượng `OUT`.
- Mỗi giao dịch phải có `transaction_id` duy nhất, `item_id > 0`, `quantity > 0`.
- Giao dịch thực hiện trong transaction SQLite (`BEGIN IMMEDIATE`) để tránh hai yêu cầu đồng thời cùng đọc một số tồn cũ rồi cùng xuất vượt tồn.
- Cùng `transaction_id` và cùng payload: trả lại kết quả cũ với `duplicate: true`, không ghi thêm dòng.
- Cùng `transaction_id` nhưng payload khác: từ chối HTTP 409.
- Xuất vượt tồn: từ chối HTTP 409 và không ghi giao dịch.
- DB mặc định: `smartstock/data/processed/inventory.sqlite3`; có thể đổi bằng `SMARTSTOCK_LEDGER_DB`. File DB không commit lên Git.

## 6. Hợp đồng dự báo từ Role C và API mock

Mặc định API tìm `smartstock/data/processed/forecast_7d.csv`; có thể đặt đường dẫn khác bằng `SMARTSTOCK_FORECAST_CSV`. `SMARTSTOCK_FORECAST_MODE` hỗ trợ `auto` (mặc định: dùng CSV nếu có, nếu chưa có thì trả mock), `mock` (luôn trả mock), và `csv` (bắt buộc có CSV, thiếu file trả 503).

Schema ưu tiên: `item_id`, `forecast_date`, `predicted_sales`, `as_of_date`, `model_version`. Backend cũng hỗ trợ schema cũ `date`, `item`, `forecast` (và tùy chọn `model`). API yêu cầu đủ số dòng cho mặt hàng và số ngày được gọi.

**Quan trọng:** Mock chỉ phục vụ tích hợp API/UI trong tuần 1, không phải dự báo thật và không được dùng tính MAE/WAPE hay viết kết luận mô hình. Khi cần nghiệm thu với file thật, đặt `SMARTSTOCK_FORECAST_MODE=csv`; nếu thiếu file hoặc schema sai, API trả HTTP 503. C cần xuất artifact đúng schema để hoàn tất tích hợp thật.

## 7. Công thức đề xuất đặt hàng hiện tại

```text
target_stock = ceil(sum(predicted_sales trong lead_time_days) + safety_stock)
suggested_order_qty = max(0, target_stock - on_hand)
```

Mặc định `lead_time_days=2`, `safety_stock=0`. Đây là baseline minh họa để API chạy và tích hợp; chưa thay thế chính sách tồn kho do Role D thiết kế. Nhóm cần chốt lead time, tồn an toàn và quy ước sự kiện trước khi báo cáo đây là chính sách chính thức.

## 8. Kiểm thử

Chạy test phần E:

```powershell
python -m pytest tests/test_ledger.py tests/test_backend_api.py -q
```

Chạy toàn bộ test repository:

```powershell
python -m pytest -q
```

Các tình huống được kiểm tra: nhập/xuất làm thay đổi tồn đúng; giao dịch lặp không cộng tồn hai lần; dùng lại ID với payload khác bị từ chối; xuất vượt tồn bị chặn; quantity không hợp lệ bị từ chối; API forecast trả 7 dòng CSV hoặc JSON mock có nhãn; chế độ bắt buộc CSV trả 503 khi thiếu file; order suggestion tính theo baseline.

## 9. Các việc cần phối hợp trước khi merge

- **C:** Xác nhận schema `forecast_7d.csv`, tên trường ID mặt hàng, ý nghĩa `as_of_date` và `model_version`; xuất file dự báo thật.
- **D:** Xác nhận đầu vào/đầu ra cần dùng cho mô phỏng; duyệt hoặc thay công thức order suggestion, lead time, safety stock và xử lý đơn đang chờ.
- **F:** Xác nhận JSON request/response trong `API_DRAFT.md`, tích hợp dashboard và hiển thị rõ `is_mock=true` khi dùng dữ liệu demo.
- **Cả nhóm:** Review `INTERFACES.md`, chạy `python -m pytest -q`, xác nhận không commit CSV Kaggle, SQLite DB, `.env` hoặc môi trường ảo.

## 10. Giới hạn và trạng thái bàn giao

- Backend hiện là API tối thiểu chạy local, chưa có đăng nhập, phân quyền, audit log bảo mật, migration framework, backup/restore hoặc triển khai production.
- Forecast API đọc file artifact của C khi có; nếu chưa có thì trả dữ liệu mock được gắn nhãn. API chưa gọi trực tiếp model object của C vì repository gốc chưa có giao diện inference hoàn chỉnh.
- Order suggestion là baseline, không phải kết quả mô phỏng đã được D nghiệm thu.
- Dữ liệu tồn kho không được xem là tồn kho thực tế của cửa hàng.

**Điều kiện bàn giao chính thức:** PR được review/merge; test phần E và toàn repo chạy đạt trên máy thành viên; C cung cấp forecast artifact; F xác nhận UI gọi API; D và nhóm duyệt giả định đề xuất đặt hàng.

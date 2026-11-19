# SMARTSTOCK-FORECASTER — ROLE E HANDOFF

> Tài liệu bàn giao kỹ thuật của thành viên **E – Backend & sổ kho tối thiểu** cho **C (Forecast Modeling)**, **D (Inventory Simulation)** và **F (Frontend / Integration)**.
>
> **Trạng thái:** Backend mock và SQLite ledger đã được triển khai trong bản làm việc này. JSON contract là bản đề xuất để C/D/F xác nhận; tích hợp đầu-cuối chỉ hoàn tất sau khi C xuất forecast thật, D duyệt giả định đặt hàng và F kiểm thử giao diện.

## 1. Mục đích và giới hạn

E cung cấp API cho dự báo 1–7 ngày, tồn kho, lịch sử giao dịch, nhập–xuất có idempotency và đề xuất đặt hàng baseline. E không huấn luyện mô hình, không quyết định chính sách mô phỏng cuối cùng và không xây dashboard.

Kaggle `train.csv` chỉ có doanh số (`date`, `store`, `item`, `sales`), không có tồn kho thật. Vì vậy mọi giao dịch và tồn kho trong ledger là dữ liệu mô phỏng/vận hành do nhóm nhập.

## 2. Các file và hợp đồng

- `smartstock/data/ledger.py`: SQLite ledger; atomic IN/OUT; chống giao dịch trùng; chặn tồn âm.
- `backend/api.py`: FastAPI routes `/health`, `/forecast`, `/inventory`, `/transactions`, `/order-suggestion`.
- `backend/services.py`: adapter đọc forecast CSV của C hoặc trả JSON mock có gắn nhãn nếu chưa có artifact.
- `tests/test_ledger.py`, `tests/test_backend_api.py`: test phần E.
- `docs/design/API_DRAFT.md`, `docs/design/INTERFACES.md`: API và data contract.
- Chi tiết quy trình: `docs/ROLE_E_STEP1.md`.

Forecast artifact ưu tiên các cột `item_id`, `forecast_date`, `predicted_sales`, `as_of_date`, `model_version`, lưu mặc định tại `smartstock/data/processed/forecast_7d.csv` hoặc đặt biến `SMARTSTOCK_FORECAST_CSV`. Khi chưa có file, mode `auto` trả JSON demo có `is_mock=true`; dùng mode `csv` để bắt buộc đọc file thật.

## 3. Chạy lại

Mặc định mode `auto`: API dùng CSV khi file có mặt, nếu chưa có thì trả mẫu JSON với `is_mock=true`. Có thể đặt `$env:SMARTSTOCK_FORECAST_MODE="csv"` để bắt buộc dùng forecast thật hoặc `mock` để luôn chạy demo.

```powershell
python -m pip install -r requirements.txt
python -m uvicorn backend.api:app --reload
```

Swagger: `http://127.0.0.1:8000/docs`.

```powershell
python -m pytest tests/test_ledger.py tests/test_backend_api.py -q
python -m pytest -q
```

## 4. Quy tắc giao dịch

`POST /transactions` nhận `transaction_id`, `item_id`, `transaction_type` (`IN`/`OUT`), `quantity`, `note`. Cùng ID + payload không ghi lặp; cùng ID + payload khác trả 409; xuất vượt tồn trả 409. Tồn được tính từ tổng IN trừ OUT.

## 5. Việc cần xác nhận trước nghiệm thu

- C xác nhận schema đề xuất trong `INTERFACES.md` và xuất forecast artifact thật.
- D xác nhận contract mô phỏng, chốt lead time, safety stock và chính sách đặt hàng.
- F xác nhận cấu trúc JSON và kiểm thử tích hợp dashboard, bao gồm cờ `is_mock`.
- Nhóm chạy toàn bộ pytest và review PR.

**Giới hạn:** Chưa có authentication/authorization, production deployment, backup DB; forecast endpoint phụ thuộc artifact của C; order suggestion hiện là baseline đơn giản, chưa phải chính sách D nghiệm thu.

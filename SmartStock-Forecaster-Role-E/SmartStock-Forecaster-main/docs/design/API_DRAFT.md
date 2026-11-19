# API – Backend tối thiểu (Role E)

**Phiên bản đề xuất tuần 1 – cần C/D/F xác nhận trước mốc khóa contract 25/11.**

Base URL khi chạy local: `http://127.0.0.1:8000`. Swagger UI: `/docs`.

## Endpoints

| Method | Endpoint | Mục đích |
|---|---|---|
| `GET` | `/health` | Kiểm tra backend hoạt động |
| `GET` | `/forecast?item_id=1&days=7` | Lấy dự báo 1–7 ngày; tự trả JSON mock có gắn nhãn nếu chưa có file của C |
| `GET` | `/inventory?item_id=1` | Lấy tồn hiện tại; bỏ `item_id` để lấy tất cả |
| `GET` | `/transactions?item_id=1&limit=100` | Lịch sử nhập/xuất |
| `POST` | `/transactions` | Ghi giao dịch nhập (`IN`) hoặc xuất (`OUT`) |
| `GET` | `/order-suggestion?item_id=1&lead_time_days=2&safety_stock=0` | Đề xuất lượng đặt baseline |

## GET /forecast

Ví dụ response khi đang ở chế độ mock (số liệu minh họa, không phải dự báo thật):

```json
{
  "item_id": 1,
  "days": 2,
  "source": "mock",
  "is_mock": true,
  "forecast": [
    {
      "item_id": 1,
      "forecast_date": "YYYY-MM-DD",
      "predicted_sales": 3.0,
      "as_of_date": "YYYY-MM-DD",
      "model_version": "mock-demo-v1",
      "source": "mock",
      "is_mock": true
    },
    {
      "item_id": 1,
      "forecast_date": "YYYY-MM-DD",
      "predicted_sales": 4.0,
      "as_of_date": "YYYY-MM-DD",
      "model_version": "mock-demo-v1",
      "source": "mock",
      "is_mock": true
    }
  ]
}
```

Khi file dự báo của C có mặt và mode là `auto`, API đọc CSV và trả `source: "csv"`, `is_mock: false`. Frontend phải hiển thị nhãn dữ liệu demo khi `is_mock=true`; không đưa mock vào báo cáo đánh giá mô hình.

## POST /transactions

Request nhập 20 đơn vị:

```json
{
  "transaction_id": "receipt-2026-0001",
  "item_id": 1,
  "transaction_type": "IN",
  "quantity": 20,
  "note": "Nhập hàng demo"
}
```

Response thành công mẫu:

```json
{
  "transaction_id": "receipt-2026-0001",
  "item_id": 1,
  "transaction_type": "IN",
  "quantity": 20,
  "balance_after": 20,
  "created_at": "2026-11-19T00:00:00+00:00",
  "duplicate": false
}
```

Để xuất kho, đổi `transaction_type` thành `OUT` và cung cấp `transaction_id` mới. `transaction_type` chỉ nhận `IN` hoặc `OUT`; `item_id` và `quantity` phải là số nguyên dương. `transaction_id` là khóa idempotency.

- Gửi lại cùng `transaction_id` và cùng payload: không ghi thêm lần nữa, response có `duplicate: true`.
- Dùng lại `transaction_id` với payload khác: HTTP `409`.
- Xuất vượt tồn: HTTP `409`; tồn không bị âm.
- Payload sai: HTTP `422`.

## Hợp đồng file dự báo cho Role C → Role E

Mặc định backend đọc `smartstock/data/processed/forecast_7d.csv`. Có thể đổi bằng `SMARTSTOCK_FORECAST_CSV`.

Schema ưu tiên:

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `item_id` | int | Mã mặt hàng |
| `forecast_date` | YYYY-MM-DD | Ngày được dự báo |
| `predicted_sales` | số không âm | Doanh số/nhu cầu dự báo |
| `as_of_date` | YYYY-MM-DD | Ngày chốt dữ liệu đầu vào dự báo |
| `model_version` | text | Tên/phiên bản mô hình |

Backend cũng nhận schema tương thích cũ `date,item,forecast` (có thể thêm `model`). Mỗi mặt hàng phải có đủ số dòng yêu cầu cho endpoint.

## Chế độ mock / CSV

Biến môi trường `SMARTSTOCK_FORECAST_MODE`:

- `auto` (mặc định): dùng CSV nếu file tồn tại; nếu chưa có file thì trả JSON mock có `is_mock: true`.
- `mock`: luôn trả JSON demo có nhãn mock.
- `csv`: bắt buộc có file CSV của C; nếu thiếu hoặc sai schema thì HTTP `503`.

Mock chỉ để C/D/F tích hợp giao diện và API trong tuần 1. Không dùng số liệu mock để tính MAE/WAPE hoặc kết luận mô hình.

## Công thức đề xuất đặt hàng

`target_stock = ceil(sum(predicted_sales trong lead_time_days) + safety_stock)`

`suggested_order_qty = max(0, target_stock - on_hand)`

Đây là công thức baseline để kiểm thử kết nối. Lead time mặc định 2 ngày; safety stock mặc định 0. Role D cần duyệt hoặc thay thế công thức và giả định trước khi coi đây là chính sách nghiệp vụ chính thức.

## Lưu trữ và giới hạn

Sổ kho SQLite mặc định nằm tại `smartstock/data/processed/inventory.sqlite3` (đã được `.gitignore`). Có thể đổi bằng `SMARTSTOCK_LEDGER_DB`. Dữ liệu nhập/xuất là dữ liệu mô phỏng/vận hành do nhóm nhập, không được suy ra từ `train.csv` Kaggle. API chạy local, chưa có authentication/authorization hoặc triển khai production.

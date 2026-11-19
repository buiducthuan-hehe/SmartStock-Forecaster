# Hợp đồng giữa các module

Mọi thay đổi định dạng phải sửa ở đây và báo cả nhóm. Đây là **bản đề xuất để C/D/F review trong tuần 1**, chưa được coi là contract đã khóa cho tới khi các vai trò xác nhận.

## Dữ liệu đầu vào (Role A)
- Cột: `date`, `store`, `item`, `sales`.
- Đây là dữ liệu doanh số lịch sử; không có tồn kho thực hoặc giao dịch nhập/xuất.

## Đầu ra dự báo (Role B/C → Role E/F)
Schema đề xuất để backend đọc từ `smartstock/data/processed/forecast_7d.csv`:

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `item_id` | int | Mã mặt hàng |
| `forecast_date` | `YYYY-MM-DD` | Ngày dự báo |
| `predicted_sales` | số không âm | Doanh số/nhu cầu dự báo |
| `as_of_date` | `YYYY-MM-DD` | Ngày chốt lịch sử dùng làm đầu vào |
| `model_version` | text | Tên/phiên bản mô hình |

Backend cũng hỗ trợ schema tương thích cũ `date`, `item`, `forecast` (có thể kèm `model`). Một mặt hàng cần có đủ 1–7 dòng theo số ngày API được gọi. Không đưa nhãn doanh số tương lai vào feature đầu vào mô hình.

JSON response của `GET /forecast` có `item_id`, `days`, `source`, `is_mock`, `forecast`. Mỗi phần tử forecast có `item_id`, `forecast_date`, `predicted_sales`, `as_of_date`, `model_version`, `source`, `is_mock`. F cần kiểm tra `is_mock` để gắn nhãn dữ liệu demo.

## API nhập/xuất (Role E → Role F/D)

Request `POST /transactions`:
- `transaction_id`: string duy nhất, do phía gọi tạo.
- `item_id`: int dương.
- `transaction_type`: `IN` hoặc `OUT`.
- `quantity`: int dương.
- `note`: string, tùy chọn.

Response thành công có `transaction_id`, `item_id`, `transaction_type`, `quantity`, `balance_after`, `created_at`, `duplicate`. Cùng ID + cùng payload không ghi lặp; cùng ID + payload khác trả HTTP 409. Xuất vượt tồn trả HTTP 409; payload không hợp lệ trả HTTP 422.

## Tồn kho (Role E → Role F/D)
- `GET /inventory?item_id=<id>` trả `{ "items": [{"item_id": 1, "on_hand": 20}] }`.
- Bỏ `item_id` để nhận tồn của các mặt hàng đã có giao dịch.
- Số tồn được tính từ tổng `IN - OUT`, không phải dữ liệu tồn thực tế Kaggle.

## Đầu ra mô phỏng / chính sách (Role D)
- Cột tham khảo: `date`, `item`, `policy`, `on_hand`, `order_qty`, `stockout`.
- Công thức `/order-suggestion` hiện tại chỉ là baseline để tích hợp; D cần xác nhận quy tắc lead time, safety stock, đơn đang về và thời điểm đặt hàng.

## Việc cần xác nhận để khóa contract ngày 25/11
- [ ] C xác nhận schema forecast CSV và ý nghĩa `as_of_date`, `model_version`.
- [ ] D xác nhận đầu vào/đầu ra cần cho mô phỏng và quy tắc đề xuất hàng.
- [ ] F xác nhận các trường JSON, cách xử lý lỗi và cờ `is_mock`.
- [ ] E cập nhật tài liệu/code sau khi thống nhất; không tự đổi schema sau mốc khóa.

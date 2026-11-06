# Hợp đồng giữa các module

Mọi thay đổi định dạng phải sửa ở đây và báo cả nhóm.

## Dữ liệu đầu vào (theo file Kaggle, đối chiếu tên cột thật)
- Cột dự kiến: date, store, item, sales

## Đầu ra dự báo (đề xuất)
- Cột: date, item, horizon_day, forecast, model, window_id

## Đầu ra mô phỏng (đề xuất)
- Cột: date, item, policy, on_hand, order_qty, stockout
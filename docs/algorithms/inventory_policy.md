# Inventory Policy — Chính sách đặt hàng tồn kho

> **Phụ trách:** D — Mô phỏng tồn kho & đặt hàng.
> **Trạng thái: CHƯA XÁC MINH TRIỂN KHAI.** Bản mã `smartstock/simulation/policies.py`, `simulator.py`, `metrics.py` mới nhất của D **chưa được cung cấp để đối chiếu**. Tài liệu này ghi nhận hợp đồng đầu vào và các giả định đã biết; **không tuyên bố thuật toán cụ thể đã chạy**.

## Mục tiêu

Kết nối dự báo nhu cầu 7 ngày của C với quyết định đặt hàng/mô phỏng của D, nhằm so sánh mức thiếu hàng và tồn kho. Đây là **bài toán chính sách tồn kho**, khác với bài toán dự báo `sales` của C.

## Cách hoạt động

**Phần đã xác nhận từ pipeline C6:** `smartstock/scripts/forecast.py` tạo `role_c_forecast_7d.csv` và `.json`, gồm 20 mặt hàng × 7 ngày (140 dòng) với schema:

`store, item_id, origin_date, forecast_date, horizon, predicted_sales, model_name`

**Luồng dự kiến cần D xác nhận theo source thực tế:**

1. Nhận dự báo nhu cầu theo item/ngày từ C.
2. Nhận dữ liệu trạng thái tồn kho **giả lập**, lịch đơn hàng đang chờ và thời gian giao hàng.
3. Áp dụng chính sách D đã chọn để quyết định **khi nào đặt và đặt bao nhiêu**.
4. Mô phỏng nhu cầu, giao hàng đến và tồn kho còn lại theo ngày.
5. Tổng hợp KPI và so sánh với một chính sách đối chứng.

> Chưa có code của D nên **chưa xác định** nhóm đang dùng công thức `reorder point`, `order-up-to`, `base-stock`, `fixed threshold` hay cách phối hợp cụ thể nào. Không nên đưa một công thức vào báo cáo như thể đã triển khai.

## Tham số quan trọng

Các giá trị **đã xuất hiện trong** [`smartstock/config.py`](../../smartstock/config.py):

| Cấu hình | Giá trị ban đầu | Ý nghĩa |
|---|---:|---|
| `LEAD_TIME_DAYS` | `2` | Thời gian giả định từ lúc đặt đến lúc hàng về |
| `SAFETY_Z` | `1.65` | Hệ số an toàn **dự kiến** dùng khi thiết kế mức tồn an toàn |
| `HORIZON_DAYS` | `7` | Số ngày dự báo do C xuất |

**D cần xác minh:** Trong code thực tế có sử dụng ba cấu hình này không, mức đặt tối thiểu/tối đa, cách làm tròn số lượng, tồn đầu kỳ và chính sách đối chứng là gì.

## Dữ liệu và đặc trưng dùng

- **Đầu vào chắc chắn từ C:** `role_c_forecast_7d.csv`/`.json`; `predicted_sales` là **số thực không âm**, không phải lượng nhập hàng đã làm tròn.
- **Chưa có bằng chứng tồn kho thật:** Kaggle chỉ cung cấp `date, store, item, sales`; tồn kho, lead time và đơn hàng phải được mô phỏng/giả định rồi ghi rõ trong báo cáo.
- **Đầu ra cần D chốt:** mỗi item/ngày sẽ đặt bao nhiêu, hàng về ngày nào, tồn kho sau bán, mức thiếu hàng và các KPI tổng hợp.

## Kết quả

**Chưa có kết quả chạy simulation được xác minh trong tài liệu này.** D cần bổ sung số liệu thật từ module của mình (ví dụ stockout, average inventory, số lần/số lượng đặt hàng, mức độ phục vụ) và dẫn nguồn đến `report/eval_result/simulation_results.md` khi có báo cáo.

## File nguồn cần đối chiếu trước khi nghiệm thu

- `smartstock/simulation/policies.py`: công thức chính sách đặt hàng được triển khai thực tế.
- `smartstock/simulation/simulator.py`: thứ tự cập nhật nhận hàng, bán hàng, tồn kho và đặt hàng.
- `smartstock/simulation/metrics.py`: định nghĩa KPI chính xác.
- `smartstock/scripts/run_simulation.py`: cách chạy mô phỏng.
- `docs/design/SIMULATION_ASSUMPTIONS.md`: giả định cần thống nhất với code.

## Hạn chế

- Mọi kết quả mô phỏng phụ thuộc dữ liệu tồn kho **giả lập**, lead time và chính sách đã chọn.
- Dự báo doanh số không đồng nghĩa nhu cầu thực tế nếu có mất bán vì hết hàng.
- Không công bố hiệu quả chính sách khi chưa chạy thử, chưa có baseline và chưa đối chiếu kết quả.

**Việc cần D hoàn tất:** Sau khi code D được merge/chia sẻ, thay các đoạn **“dự kiến/chưa xác minh”** bằng tên thuật toán, công thức đúng trong code, hàm cụ thể, giá trị tham số thực tế, lệnh chạy và KPI đo được.

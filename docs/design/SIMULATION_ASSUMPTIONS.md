# Giả định mô phỏng tồn kho
1. Nguồn dữ liệu và phạm vi mô phỏng

Dữ liệu công khai chỉ có lượng bán, không có dữ liệu tồn kho thực tế. Vì vậy, tồn đầu kỳ, giao dịch nhập hàng, đơn đặt hàng và các trạng thái tồn kho trong mô phỏng là DỮ LIỆU NHÓM TỰ TẠO.

Các kết luận về tình trạng thiếu hàng, lượng hàng tồn kho và hiệu quả chính sách đặt hàng chỉ có giá trị trong kịch bản mô phỏng này, không đại diện cho tồn kho thực tế của doanh nghiệp.

2. Các mục định mô phỏng

| Mục | Đề xuất | Nhóm chốt |
|---|---|---|
| Thời gian chờ hàng (lead time) | 2 ngày | L = 2 ngày, cố định, không ngẫu nhiên |
| Tần suất kiểm tra tồn | Mỗi ngày | R = 1 ngày, kiểm tra mỗi ngày |
| Tồn đầu kỳ | [điền] | I₀ = ceil(Trung bình nhu cầu Train × (L + R)). |
| Khi thiếu hàng | Bán mất (không nợ đơn) | Lost Sales: không ghi nhận đơn hàng chờ (Backorder). Nhu cầu chưa được đáp ứng bị mất. |
| Mức đặt mục tiêu | Tổng dự báo trong thời gian chờ + tồn an toàn | Tổng nhu cầu dự báo trong khoảng bảo vệ tồn kho (L + R) ngày cộng tồn kho an toàn. |
| Tồn an toàn | Tính từ sai số dự báo trên validation | SS = ceil(z × σ × √(L + R)), với z = 1,65 và σ là độ lệch chuẩn sai số dự báo một ngày trên Validation. |
| Chính sách baseline | Đặt khi tồn xuống dưới ngưỡng, số lượng cố định | Đặt hàng khi Inventory Position ≤ Reorder Point (s), với lượng đặt cố định Q. Các tham số được xác định từ Train và đóng băng. |

3. Giải thích và công thức

3.1. Tồn đầu kỳ (Initial Inventory)

Tồn kho ban đầu được thiết lập dựa trên nhu cầu trung bình của tập Train.

    I₀ = ceil(D̄_train × (L + R))

Trong đó:

D̄_train: Nhu cầu trung bình mỗi ngày trong tập Train.

L = 2: Thời gian chờ hàng.

R = 1: Chu kỳ kiểm tra tồn kho.

Với giả định trên, tồn kho ban đầu đủ đáp ứng khoảng 3 ngày nhu cầu trung bình.

3.2. Xử lý khi thiếu hàng (Lost Sales)

Mô phỏng sử dụng chính sách Lost Sales, nghĩa là nhu cầu không được đáp ứng sẽ không được chuyển thành đơn hàng chờ.

ActualSales_t = min(Demand_t, AvailableInventory_t)

LostSales_t = max(0, Demand_t - AvailableInventory_t)

Trong đó:

Demand_t: Nhu cầu thực tế tại ngày t.

AvailableInventory_t: Lượng hàng có thể bán tại ngày t.

ActualSales_t: Lượng hàng thực tế bán được.

LostSales_t: Lượng nhu cầu bị mất do thiếu hàng.

Nhu cầu thực tế vẫn được giữ nguyên để đánh giá độ chính xác của mô hình dự báo, kể cả khi xảy ra thiếu hàng.

3.3. Inventory Position

Inventory Position (IP) được sử dụng để xác định trạng thái tồn kho phục vụ quyết định đặt hàng.

IP_t = OnHand_t + OnOrder_t

Trong đó:

OnHand_t: Lượng hàng hiện có trong kho.

OnOrder_t: Lượng hàng đã đặt nhưng chưa được nhận.

Do mô phỏng sử dụng Lost Sales nên không có lượng đơn hàng tồn đọng (Backorder).

3.4. Mức đặt hàng mục tiêu (Target Inventory)

Do chu kỳ kiểm tra tồn kho là 1 ngày và thời gian chờ hàng là 2 ngày, khoảng bảo vệ tồn kho được xác định:

Protection Period = L + R = 3 ngày.

Mức tồn kho mục tiêu:

Target_t = Σ Forecast_(t+k) + SS, với k = 0, 1, 2.

Trong đó:

Forecast_(t+k): Nhu cầu dự báo tại ngày t+k.

SS: Tồn kho an toàn.

Lượng hàng cần đặt:

OrderQty_t = max(0, Target_t - IP_t)

Chính sách này cho phép lượng hàng đặt thay đổi theo nhu cầu dự báo và trạng thái tồn kho hiện tại.

3.5. Tồn kho an toàn (Safety Stock)

Tồn kho an toàn được sử dụng để hạn chế rủi ro thiếu hàng khi nhu cầu thực tế khác với nhu cầu dự báo.

SS = ceil(z × σ × √(L + R))

Trong đó:

z = 1,65: Hệ số tương ứng mức phục vụ khoảng 95% theo một phía.

σ: Độ lệch chuẩn sai số dự báo nhu cầu một ngày trên tập Validation.

L + R = 3: Khoảng bảo vệ tồn kho.

Sai số dự báo:

Error_t = ActualDemand_t - Forecast_t

Độ lệch chuẩn σ được tính từ các sai số dự báo trên Validation.

Giá trị SS được xác định trước khi chạy mô phỏng Test và giữ cố định trong quá trình đánh giá.

Lưu ý: Công thức giả định sai số dự báo giữa các ngày độc lập và có độ biến động tương đối ổn định.

3.6. Chính sách Baseline

Baseline được sử dụng làm chính sách đối chứng để đánh giá hiệu quả của chính sách đặt hàng dựa trên dự báo.

Chính sách Baseline sử dụng lượng đặt hàng cố định và ngưỡng đặt hàng được xác định từ dữ liệu Train.

Ngưỡng đặt hàng (Reorder Point):

s = ceil(D̄_train × (L + 1)) + SS_fixed

Lượng đặt hàng cố định:

Q = ceil(D̄_train × 7)

Quy tắc đặt hàng:

Nếu IP_t ≤ s: Đặt hàng với số lượng Q.

Nếu IP_t > s: Không đặt hàng.

Trong đó:

s: Ngưỡng tồn kho kích hoạt đặt hàng.

Q: Số lượng hàng đặt cố định mỗi lần.

SS_fixed: Tồn kho an toàn cố định được xác định trước từ dữ liệu Train.

Các tham số s, Q và SS_fixed được giữ nguyên trong toàn bộ quá trình mô phỏng Test, không điều chỉnh theo dữ liệu Test.

4. Trình tự mô phỏng mỗi ngày

Kiểm tra và nhận các đơn hàng đã đến hạn giao.

Cập nhật lượng hàng tồn kho hiện tại (OnHand).

Cập nhật lượng hàng đang vận chuyển (OnOrder).

Xác định Inventory Position.

Thực hiện dự báo nhu cầu và quyết định đặt hàng theo chính sách đang kiểm thử.

Phát sinh nhu cầu thực tế trong ngày.

Tính lượng bán thực tế và lượng nhu cầu bị mất (Lost Sales).

Cập nhật tồn kho cuối ngày và lưu kết quả mô phỏng.

Các đơn hàng mới được đặt sẽ được ghi nhận trong OnOrder và được nhận sau thời gian chờ hàng L = 2 ngày.

5. Chỉ số đánh giá mô phỏng

Các chính sách đặt hàng được đánh giá bằng những chỉ số sau:

Chỉ số

Ý nghĩa

Total Lost Sales

Tổng nhu cầu bị mất do thiếu hàng.

Stockout Days

Số ngày xảy ra tình trạng thiếu hàng.

Average Inventory

Lượng tồn kho trung bình trong thời gian mô phỏng.

Total Order Quantity

Tổng số lượng hàng đã đặt.

Number of Orders

Tổng số lần đặt hàng.
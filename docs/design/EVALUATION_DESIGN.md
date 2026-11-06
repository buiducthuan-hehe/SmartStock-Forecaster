# Thiết kế đánh giá

| Mục | Đề xuất | Nhóm chốt |
|---|---|---|
| Chân trời dự báo | Từng ngày trong 7 ngày tới | [điền] |
| Chia dữ liệu | train / validation / test THEO THỜI GIAN | [điền] |
| Số cửa sổ kiểm tra | 4-6 cửa sổ 7 ngày nối tiếp nhau | [điền] |
| Chỉ số dự báo | MAE, WAPE (khi tổng nhu cầu khác 0) | [điền] |
| Gộp chỉ số | Theo mặt hàng rồi gộp, hay gộp chung | [điền] |
| Baseline | Ngày gần nhất; cùng ngày tuần trước | [điền] |

Nguyên tắc: chỉ dùng thông tin có sẵn tại thời điểm dự báo; không dùng test để chọn mô hình.
"""Tham số chung. Các giá trị dưới đây là GỢI Ý BAN ĐẦU, nhóm chốt lại sau khi khám phá dữ liệu."""

SEED = 42

# Dự báo
HORIZON_DAYS = 7      # dự báo từng ngày trong 7 ngày tới
N_WINDOWS = 5         # số cửa sổ kiểm tra nối tiếp nhau (dự kiến 4-6)

# Phạm vi dữ liệu (chốt sau bước EDA)
STORE_ID = None       # cửa hàng được chọn
ITEM_IDS = []         # 10-20 mặt hàng được chọn

# Giả định mô phỏng tồn kho (xem docs/design/SIMULATION_ASSUMPTIONS.md)
LEAD_TIME_DAYS = 2
SAFETY_Z = 1.65       # hệ số tồn an toàn ban đầu, có thể điều chỉnh
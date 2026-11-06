# API dự kiến

- GET  /forecast?item=<id>&days=7        dự báo nhu cầu
- GET  /inventory                         tồn kho hiện tại
- POST /transactions                      nhập/xuất, có mã giao dịch duy nhất, chống ghi trùng
- GET  /order-suggestion?item=<id>        đề xuất đặt hàng
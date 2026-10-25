# HƯỚNG DẪN CÀI ĐẶT VÀ CHẠY SMARTSTOCK-FORECASTER

## 1. Yêu cầu trước khi bắt đầu

Máy cần có:
- Git
- Python 3.11
- VS Code
- Extensions Python và Jupyter trong VS Code
- Tài khoản Kaggle
- Quyền truy cập GitHub repository của nhóm

## 2. Clone project từ GitHub

Mở VS Code → Terminal → New Terminal.

Chạy lần lượt:

```powershell
cd "$HOME\Downloads"
git clone https://github.com/buiducthuan-hehe/SmartStock-Forecaster.git
cd SmartStock-Forecaster
code .
```

Nếu đã clone project trước đó thì không cần clone lại. Mở thư mục project và chạy `git pull origin main` khi đang ở nhánh `main` và không có thay đổi cục bộ cần xử lý.

## 3. Tạo môi trường Python

Mở Terminal tại thư mục gốc của project.

Tạo môi trường:

```powershell
py -3.11 -m venv .venv
```

Kích hoạt:

```powershell
.\.venv\Scripts\Activate.ps1
```

Nếu PowerShell chặn việc kích hoạt:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Sau đó kích hoạt lại.

Cài các thư viện cần thiết để chạy ba Notebook hiện tại:

```powershell
python -m pip install --upgrade pip
python -m pip install pandas numpy matplotlib jupyter ipykernel
```

Kiểm tra:

```powershell
python -c "import pandas, numpy, matplotlib; print('MOI TRUONG OK')"
```

Nếu xuất hiện `MOI TRUONG OK` thì môi trường đã hoạt động.

## 4. Tải dữ liệu Kaggle

Link dữ liệu chính thức:

https://www.kaggle.com/competitions/demand-forecasting-kernels-only/data

Thực hiện:
1. Đăng nhập Kaggle.
2. Đọc và chấp nhận Competition Rules nếu được yêu cầu.
3. Chọn mục Data.
4. Tải file `train.csv` (hoặc Download All rồi giải nén).
5. Mở thư mục project trong VS Code.
6. Vào `data/raw/`.
7. Copy file `train.csv` vào đây.

Cấu trúc đúng:

```text
SmartStock-Forecaster/
├── data/
│   ├── raw/
│   │   └── train.csv
│   └── processed/
├── docs/
├── notebooks/
│   ├── 01_data_audit.ipynb
│   ├── 02_time_split.ipynb
│   └── 03_baseline.ipynb
```

**Lưu ý:** Không đổi tên file thành `Train.csv`, `train (1).csv` hoặc dùng `test.csv` thay thế.

Kiểm tra file bằng Terminal:

```powershell
Test-Path .\data\raw\train.csv
```

Kết quả phải là `True`.

## 5. Chạy các Notebook theo đúng thứ tự

Trong VS Code, mở thư mục `notebooks`.

### Notebook 1: `01_data_audit.ipynb`

Chức năng:
- Đọc dữ liệu Kaggle.
- Kiểm tra dữ liệu thiếu, trùng lặp, doanh số âm.
- Phân tích doanh số theo ngày, tuần, tháng, năm.
- Lọc 1 cửa hàng và 20 mặt hàng.

Cách chạy:
1. Mở `01_data_audit.ipynb`.
2. Nhấn Select Kernel ở góc trên bên phải.
3. Chọn Python thuộc `.venv`.
4. Nhấn **Run All**.

Kết quả:
- Đọc được 913.000 bản ghi gốc.
- Lọc được 36.520 bản ghi.
- Tạo file `data/processed/store1_items20.csv`.

### Notebook 2: `02_time_split.ipynb`

Chức năng:
- Chia dữ liệu theo thời gian.
- Kiểm tra Train/Validation/Test.
- Lưu các tập dữ liệu.

Cách chạy:
1. Mở `02_time_split.ipynb`.
2. Chọn Kernel `.venv`.
3. Nhấn **Run All**.

Kết quả dự kiến:
- Train: 29.220 dòng.
- Validation: 5.460 dòng.
- Test: 1.840 dòng.

Tạo ba file trong `data/processed/`:
- `train_2013_2016.csv`
- `val_2017_01_09.csv`
- `test_2017_10_12.csv`

### Notebook 3: `03_baseline.ipynb`

Chức năng:
- Xây dựng hai phương pháp dự báo: Last Value và Seasonal Naive.
- Dự báo nhu cầu 7 ngày.
- Tính MAE và WAPE.
- Phân tích kết quả theo mặt hàng và ngày dự báo.
- Tạo báo cáo kết quả.

Cách chạy:
1. Mở `03_baseline.ipynb`.
2. Chọn Kernel `.venv`.
3. Nhấn **Run All**.

Kết quả Validation tham chiếu của nhóm:

| Model | MAE | WAPE |
|---|---:|---:|
| Last Value | 11.656 | 20.670% |
| Seasonal Naive | 8.521 | 15.111% |

Kết quả cần được chạy lại trên máy mỗi thành viên để xác nhận.

## 6. Các lỗi thường gặp

**Lỗi `FileNotFoundError`**

Nguyên nhân: Không tìm thấy file CSV.

Cách xử lý: Kiểm tra `data/raw/train.csv` và bảo đảm Notebook 1 đã tạo dữ liệu xử lý trước khi chạy Notebook 2.

**Lỗi `ModuleNotFoundError`**

Nguyên nhân: Thiếu thư viện hoặc chọn sai môi trường.

Cách xử lý:

```powershell
python -m pip install pandas numpy matplotlib jupyter ipykernel
```

Sau đó chọn lại Kernel `.venv`.

**Lỗi `NameError: df is not defined`**

Nguyên nhân: Chạy Cell sau trước khi chạy Cell trước.

Cách xử lý: Restart Kernel rồi nhấn Run All theo thứ tự.

**Notebook 3 không tìm thấy dữ liệu**

Nguyên nhân: Chưa chạy Notebook 1 hoặc Notebook 2.

Cách xử lý: Chạy lần lượt `01` → `02` → `03`.

## 7. Quy định khi làm việc nhóm

- Không push file CSV gốc hoặc dữ liệu xử lý lên GitHub.
- Không push `.env`, `.venv` hoặc thông tin đăng nhập.
- Không sử dụng tập Test để điều chỉnh mô hình.
- Kiểm tra thay đổi trước khi commit.
- Ưu tiên làm trên nhánh riêng và tạo Pull Request để review.
- Nếu có lỗi, gửi ảnh lỗi Terminal/Notebook để nhóm cùng xử lý.

## 8. Tài liệu tham khảo

- Nguồn dữ liệu: https://www.kaggle.com/competitions/demand-forecasting-kernels-only
- Kết quả Baseline: `docs/baseline_results.md`

# ROLE A — BƯỚC A7: CHỐT TÀI LIỆU, GIT, PR VÀ BÀN GIAO

**Mục tiêu:** Chốt vai trò A với **một** hướng dẫn rõ ràng để B/C tự chạy lại, không commit dữ liệu Kaggle, không ghi đè code thành viên khác. Không cần sửa các module A1–A6 vốn đã chạy đạt.

## 1. File cần đưa vào repo

- `docs/ROLE_A_HANDOFF.md` — tài liệu bàn giao chính thức cho B và C.
- `docs/ROLE_A_STEP7.md` — checklist này.
- Cần xác nhận `docs/TEAM_PLAN.md` đang là bản **6 thành viên**, không lẫn file kế hoạch 5 thành viên cũ.
- `docs/design/DATA_NOTES.md`, `docs/SETUP.md` và `README.md` cần liên kết tới tài liệu bàn giao nếu nhóm muốn cập nhật; **không tự ghi đè** tài liệu người khác.

## 2. Kiểm tra dữ liệu không bị đưa lên Git

Kiểm tra từ gốc project:

```powershell
git status --short
git check-ignore -v smartstock/data/raw_data/train.csv
git check-ignore -v smartstock/data/processed/train_features_7d.csv
git check-ignore -v smartstock/data/processed/role_a_verification.json
```

**Cả ba file dữ liệu ở trên đều phải bị ignore.** Nếu lệnh JSON không in ra gì, hãy **mở `.gitignore` ở gốc repo** và thêm ba dòng sau nếu chưa có:

```gitignore
smartstock/data/raw_data/*.csv
smartstock/data/processed/*.csv
smartstock/data/processed/*.json
```

Lưu rồi chạy lại `git check-ignore -v` để xác nhận. `git check-ignore` kiểm tra file **chưa được Git track**; kiểm tra thêm:

```powershell
git ls-files smartstock/data/raw_data/train.csv
git ls-files smartstock/data/processed
```

Lệnh thứ hai có thể thấy `.gitkeep` đã được theo dõi, nhưng **không được xuất hiện dữ liệu CSV/JSON**. Nếu file dữ liệu đã bị track, **dừng trước commit/push**, báo nhóm để xử lý việc loại file ra khỏi index (và xem lại lịch sử nếu đã lỡ push).

## 3. Kiểm tra kỹ thuật cuối cùng

```powershell
python -m pytest smartstock/tests/test_role_a_data_collection.py smartstock/tests/test_role_a_data_cleaning.py smartstock/tests/test_role_a_data_selection.py smartstock/tests/test_role_a_time_split.py smartstock/tests/test_role_a_forecast_features.py smartstock/tests/test_role_a_integration.py -q
python -m smartstock.data.scripts.verify_role_a --check-repeat
python -m pytest -q
```

**Kỳ vọng:** 70/70 bài test vai trò A, A6 PASSED; kiểm thử toàn repo cần xem kết quả thực tế, không tự coi là đạt nếu có lỗi.

Trong ảnh hiện tại VS Code hiển thị **50 Problems**: mở `View > Problems` hoặc `Ctrl+Shift+M`, lọc lỗi mức **Error** trước, xác nhận chúng có phải lỗi của module Role A hay chỉ cảnh báo từ thư viện/import. Gửi nội dung lỗi cho nhóm nếu không xử lý được; không merge bất chấp lỗi thực tế.

## 4. Commit các thay đổi còn thiếu

Bạn đã có commit A1–A5 trên nhánh `docs/smartstock-data-setup`. Trước khi commit A6/A7, kiểm tra:

```powershell
git branch --show-current
git status --short
git log -5 --oneline
```

Chỉ stage những file đúng trách nhiệm (A6 mới và A7 mới, cộng `.gitignore` **nếu** đã sửa):

```powershell
git add smartstock/data/scripts/verify_role_a.py
git add smartstock/tests/test_role_a_integration.py
git add docs/ROLE_A_STEP6.md
git add docs/ROLE_A_HANDOFF.md
git add docs/ROLE_A_STEP7.md
# Nếu vừa cập nhật .gitignore thì thực hiện thêm: git add .gitignore

git diff --cached --name-only
git diff --cached --check
```

Chỉ commit nếu **danh sách stage đúng kỳ vọng**. Nếu có file lạ đã stage trước đó, phải xử lý trước. Không dùng `git add .` lúc này.

```powershell
git commit -m "docs(data): finalize role A integration and handoff"
git push -u origin HEAD
git status
```

Nếu đã commit A6 riêng, có thể stage/commit chỉ hai tài liệu A7 và `.gitignore` thay vì lặp lại. Nếu báo `nothing to commit`, xem `git log -5 --oneline` và `git status` — không tự coi commit mới đã xảy ra.

## 5. Tạo Pull Request an toàn

Vì nhánh hiện tại tên `docs/smartstock-data-setup` dù chứa cả code, **không cần đổi tên nhánh lúc này**. Trên GitHub mở tab Pull Requests > New pull request:

- **base**: `main` (nếu nhánh `feature/restructure` đã merge vào `main`, như ảnh GitHub gần đây).
- **compare**: `docs/smartstock-data-setup`.
- Xem **Files changed**: chỉ nguồn `.py`, tests, `docs/*.md`, và `.gitignore` nếu sửa; tuyệt đối không chứa CSV/JSON dữ liệu.
- Kiểm tra Actions/CI và yêu cầu ít nhất B hoặc C review hợp đồng dữ liệu.
- Chỉ merge khi không có thay đổi bất ngờ và review/test đạt.

**Mẫu mô tả Pull Request** (copy lên GitHub):

```markdown
## Mục tiêu
Hoàn thiện pipeline vai trò A: A1 Collection, A2 Cleaning, A3 Selection, A4 Time Split, A5 7-day Features, A6 Integration, A7 Handoff.

## Dữ liệu & kết quả
Kaggle train.csv: 913.000 hàng. Store 1 / Item 1–20: 36.520 hàng.
Train 29.220; Val 5.460; Test 1.840.
Train features 199.780; Val features 37.380.

## Minh chứng
- A6 PASSED --check-repeat; reproduced_same_sha256 = true.
- Test riêng vai trò A: [điền kết quả thực chạy, ví dụ 70 passed].
- Test toàn repo: [điền kết quả thật].

## Hợp đồng bàn giao
Xem docs/ROLE_A_HANDOFF.md và docs/ROLE_A_STEP7.md.
Baseline B dùng A4; C dùng A5; test nội bộ giữ để đánh giá cuối.

## Review cần kiểm tra
- Không commit CSV/JSON dữ liệu.
- Không dùng target_sales trong model features.
- Mốc origin/horizon phù hợp backtest B/C.
- README/SETUP/data notes khớp đường dẫn.
```

## 6. Nghiệm thu sau merge

Sau khi nhóm merge vào `main`, B và C:

1. `git switch main` và `git pull --ff-only origin main` (chỉ khi working tree sạch).
2. Tải dữ liệu Kaggle và đặt `smartstock/data/raw_data/train.csv`.
3. Chạy `python -m smartstock.data.scripts.verify_role_a --check-repeat`.
4. Kiểm tra dữ liệu ra đúng số dòng và hàm feature/horizon không rò rỉ dữ liệu.
5. B xác nhận nhận được `train_2013_2016.csv`, `val_2017_01_09.csv`; C xác nhận `train_features_7d.csv`, `val_features_7d.csv`.
6. Cả hai phản hồi nghiệm thu vào PR hoặc issue của nhóm.

**A7 chỉ được đánh dấu hoàn tất sau review và một thành viên B/C chạy lại thành công.** Đừng ghi “đã bàn giao” trước khi có xác nhận từ nhóm.

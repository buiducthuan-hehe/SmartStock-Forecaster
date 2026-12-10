# SMARTSTOCK-FORECASTER ΓÇö ROLE E STEP 1: BACKEND & Sß╗ö KHO Tß╗ÉI THIß╗éU

> T├ái liß╗çu kß╗╣ thuß║¡t v├á b├án giao cß╗ºa th├ánh vi├¬n **E ΓÇô Backend & sß╗ò kho tß╗æi thiß╗âu**. Phß║ím vi thß╗▒c hiß╗çn b├ím theo `docs/TEAM_PLAN.md`: API dß╗▒ b├ío 7 ng├áy, API tß╗ôn kho, giao dß╗ïch nhß║¡pΓÇôxuß║Ñt, chß╗æng ghi tr├╣ng v├á kiß╗âm thß╗¡ API.
>
> **Trß║íng th├íi:** ─É├ú triß╗ân khai backend mock v├á SQLite ledger trong bß║ún l├ám viß╗çc n├áy. JSON contract d╞░ß╗¢i ─æ├óy l├á **─æß╗ü xuß║Ñt ─æß╗â C/D/F x├íc nhß║¡n**, ch╞░a tuy├¬n bß╗æ ─æ├ú ─æ╞░ß╗úc cß║ú nh├│m kh├│a. T├¡ch hß╗úp m├┤ h├¼nh dß╗▒ b├ío thß╗▒c tß║┐ chß╗ë ho├án tß║Ñt sau khi C xuß║Ñt file dß╗▒ b├ío ─æ├║ng schema v├á nh├│m chß║íy kiß╗âm thß╗¡ t├¡ch hß╗úp.
>
> **Phß║ím vi dß╗» liß╗çu:** Tß╗ôn kho v├á giao dß╗ïch l├á dß╗» liß╗çu m├┤ phß╗Ång/nhß║¡p bß╗ƒi ng╞░ß╗¥i d├╣ng. Kaggle `train.csv` chß╗ë c├│ doanh sß╗æ, kh├┤ng c├│ tß╗ôn kho thß╗▒c.

## 1. Mß╗Ñc ─æ├¡ch v├á giß╗¢i hß║ín

**E chß╗ïu tr├ích nhiß╗çm theo kß║┐ hoß║ích tuß║ºn 1 (19/11ΓÇô25/11):** Thß╗æng nhß║Ñt JSON API vß╗¢i C/D/F; ho├án thiß╗çn ledger; tß║ío API mock trß║ú JSON; kiß╗âm thß╗¡ nhß║¡p, xuß║Ñt v├á chß╗æng giao dß╗ïch tr├╣ng. C├íc endpoint ─æß╗ü xuß║Ñt gß╗ôm dß╗▒ b├ío, tß╗ôn kho, giao dß╗ïch v├á ─æß╗ü xuß║Ñt ─æß║╖t h├áng ─æß╗â F c├│ thß╗â t├¡ch hß╗úp.

**E kh├┤ng chß╗ïu tr├ích nhiß╗çm:** Thu thß║¡p/l├ám sß║ích dß╗» liß╗çu Kaggle (A), chß╗ìn/huß║Ñn luyß╗çn m├┤ h├¼nh dß╗▒ b├ío (B/C), quyß║┐t ─æß╗ïnh ch├¡nh s├ích m├┤ phß╗Ång cuß╗æi c├╣ng (D), x├óy dashboard (F), x├íc thß╗▒c ng╞░ß╗¥i d├╣ng hoß║╖c triß╗ân khai production.

## 2. C├íc file phß╗Ñ tr├ích v├á vai tr├▓

| File | Chß╗⌐c n─âng | Bß║▒ng chß╗⌐ng b├án giao |
|---|---|---|
| `smartstock/data/ledger.py` | SQLite ledger; nhß║¡p `IN`, xuß║Ñt `OUT`; t├¡nh tß╗ôn; chß╗æng tr├╣ng; transaction atomic; chß║╖n tß╗ôn ├óm | `tests/test_ledger.py` |
| `smartstock/ledger/ledger.py` | Re-export ─æß╗â giß╗» t╞░╞íng th├¡ch vß╗¢i import path c┼⌐ | Import smoke test |
| `backend/api.py` | FastAPI routes `/health`, `/forecast`, `/inventory`, `/transactions`, `/order-suggestion` | `tests/test_backend_api.py`; Swagger `/docs` |
| `backend/services.py` | ─Éß╗ìc forecast CSV cß╗ºa C; nß║┐u ch╞░a c├│ file th├¼ trß║ú JSON mock c├│ nh├ún `is_mock=true`; chß║┐ ─æß╗Ö `csv` bß║»t buß╗Öc d├╣ng file thß║¡t | API forecast tests |
| `docs/design/API_DRAFT.md` | Request/response, status code, c├┤ng thß╗⌐c order suggestion | T├ái liß╗çu API |
| `docs/design/INTERFACES.md` | Hß╗úp ─æß╗ông dß╗» liß╗çu A/B/C/D/E | Data contract |
| `tests/test_ledger.py` | Test nhß║¡p/xuß║Ñt, idempotency, conflict, tß╗ôn ├óm, quantity kh├┤ng hß╗úp lß╗ç | pytest |
| `tests/test_backend_api.py` | Test API health, transaction, forecast CSV/mock, order suggestion v├á lß╗ùi khi bß║»t buß╗Öc CSV nh╞░ng file thiß║┐u | pytest + FastAPI TestClient |

## 3. C├ái ─æß║╖t v├á chß║íy tr├¬n Windows / VS Code

Mß╗ƒ PowerShell Terminal tß║íi th╞░ mß╗Ñc gß╗æc repository (c├╣ng cß║Ñp `requirements.txt`):

```powershell
# Tß║ío v├á k├¡ch hoß║ít m├┤i tr╞░ß╗¥ng ß║úo (nß║┐u ch╞░a c├│)
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# C├ái dependency
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Khß╗ƒi ─æß╗Öng API
python -m uvicorn backend.api:app --reload
```

Mß╗ƒ `http://127.0.0.1:8000/docs` ─æß╗â thß╗¡ API bß║▒ng Swagger. Health check: `http://127.0.0.1:8000/health`.

Nß║┐u PowerShell chß║╖n k├¡ch hoß║ít m├┤i tr╞░ß╗¥ng ß║úo, chß║íy `Set-ExecutionPolicy -Scope Process Bypass` trong terminal hiß╗çn tß║íi rß╗ôi k├¡ch hoß║ít lß║íi. Nß║┐u ─æ├ú c├│ `venv`/`.venv`, kh├┤ng cß║ºn tß║ío m├┤i tr╞░ß╗¥ng thß╗⌐ hai.

## 4. Hß╗úp ─æß╗ông API (bß║ún ─æß╗ü xuß║Ñt ─æß╗â C/D/F x├íc nhß║¡n)

| Method | Endpoint | ├¥ ngh─⌐a |
|---|---|---|
| GET | `/health` | Kiß╗âm tra backend |
| GET | `/forecast?item_id=1&days=7` | Lß║Ñy 1ΓÇô7 ng├áy dß╗▒ b├ío |
| GET | `/inventory?item_id=1` | Lß║Ñy tß╗ôn mß╗Öt mß║╖t h├áng; bß╗Å tham sß╗æ ─æß╗â lß║Ñy tß║Ñt cß║ú |
| GET | `/transactions?item_id=1&limit=100` | Lß╗ïch sß╗¡ nhß║¡p/xuß║Ñt |
| POST | `/transactions` | Ghi giao dß╗ïch `IN`/`OUT` |
| GET | `/order-suggestion?item_id=1&lead_time_days=2&safety_stock=0` | T├¡nh l╞░ß╗úng ─æß║╖t baseline |

V├¡ dß╗Ñ POST nhß║¡p 20 ─æ╞ín vß╗ï:

```json
{
  "transaction_id": "receipt-2026-0001",
  "item_id": 1,
  "transaction_type": "IN",
  "quantity": 20,
  "note": "Nhß║¡p h├áng demo"
}
```

─Éß╗â xuß║Ñt kho, ─æß╗òi `transaction_type` th├ánh `OUT` v├á cung cß║Ñp `transaction_id` mß╗¢i. Kh├┤ng ─æ╞░ß╗úc d├╣ng lß║íi ID cß╗ºa giao dß╗ïch kh├íc.

`GET /forecast` trß║ú JSON c├│ `item_id`, `days`, `source`, `is_mock`, `forecast`. Khi ch╞░a c├│ file cß╗ºa C, hß╗ç thß╗æng d├╣ng dß╗» liß╗çu demo c├│ `source="mock"`, `is_mock=true`; F phß║úi hiß╗ân thß╗ï ─æ├óy l├á dß╗» liß╗çu mß║½u. Khi d├╣ng CSV thß║¡t, API trß║ú `source="csv"`, `is_mock=false`.

## 5. C╞í chß║┐ sß╗ò kho v├á chß╗æng giao dß╗ïch tr├╣ng

- SQLite l╞░u tß╗½ng giao dß╗ïch; tß╗ôn hiß╗çn tß║íi = tß╗òng sß╗æ l╞░ß╗úng `IN` trß╗½ tß╗òng sß╗æ l╞░ß╗úng `OUT`.
- Mß╗ùi giao dß╗ïch phß║úi c├│ `transaction_id` duy nhß║Ñt, `item_id > 0`, `quantity > 0`.
- Giao dß╗ïch thß╗▒c hiß╗çn trong transaction SQLite (`BEGIN IMMEDIATE`) ─æß╗â tr├ính hai y├¬u cß║ºu ─æß╗ông thß╗¥i c├╣ng ─æß╗ìc mß╗Öt sß╗æ tß╗ôn c┼⌐ rß╗ôi c├╣ng xuß║Ñt v╞░ß╗út tß╗ôn.
- C├╣ng `transaction_id` v├á c├╣ng payload: trß║ú lß║íi kß║┐t quß║ú c┼⌐ vß╗¢i `duplicate: true`, kh├┤ng ghi th├¬m d├▓ng.
- C├╣ng `transaction_id` nh╞░ng payload kh├íc: tß╗½ chß╗æi HTTP 409.
- Xuß║Ñt v╞░ß╗út tß╗ôn: tß╗½ chß╗æi HTTP 409 v├á kh├┤ng ghi giao dß╗ïch.
- DB mß║╖c ─æß╗ïnh: `smartstock/data/processed/inventory.sqlite3`; c├│ thß╗â ─æß╗òi bß║▒ng `SMARTSTOCK_LEDGER_DB`. File DB kh├┤ng commit l├¬n Git.

## 6. Hß╗úp ─æß╗ông dß╗▒ b├ío tß╗½ Role C v├á API mock

Mß║╖c ─æß╗ïnh API t├¼m `smartstock/data/processed/forecast_7d.csv`; c├│ thß╗â ─æß║╖t ─æ╞░ß╗¥ng dß║½n kh├íc bß║▒ng `SMARTSTOCK_FORECAST_CSV`. `SMARTSTOCK_FORECAST_MODE` hß╗ù trß╗ú `auto` (mß║╖c ─æß╗ïnh: d├╣ng CSV nß║┐u c├│, nß║┐u ch╞░a c├│ th├¼ trß║ú mock), `mock` (lu├┤n trß║ú mock), v├á `csv` (bß║»t buß╗Öc c├│ CSV, thiß║┐u file trß║ú 503).

Schema ╞░u ti├¬n: `item_id`, `forecast_date`, `predicted_sales`, `as_of_date`, `model_version`. Backend c┼⌐ng hß╗ù trß╗ú schema c┼⌐ `date`, `item`, `forecast` (v├á t├╣y chß╗ìn `model`). API y├¬u cß║ºu ─æß╗º sß╗æ d├▓ng cho mß║╖t h├áng v├á sß╗æ ng├áy ─æ╞░ß╗úc gß╗ìi.

**Quan trß╗ìng:** Mock chß╗ë phß╗Ñc vß╗Ñ t├¡ch hß╗úp API/UI trong tuß║ºn 1, kh├┤ng phß║úi dß╗▒ b├ío thß║¡t v├á kh├┤ng ─æ╞░ß╗úc d├╣ng t├¡nh MAE/WAPE hay viß║┐t kß║┐t luß║¡n m├┤ h├¼nh. Khi cß║ºn nghiß╗çm thu vß╗¢i file thß║¡t, ─æß║╖t `SMARTSTOCK_FORECAST_MODE=csv`; nß║┐u thiß║┐u file hoß║╖c schema sai, API trß║ú HTTP 503. C cß║ºn xuß║Ñt artifact ─æ├║ng schema ─æß╗â ho├án tß║Ñt t├¡ch hß╗úp thß║¡t.

## 7. C├┤ng thß╗⌐c ─æß╗ü xuß║Ñt ─æß║╖t h├áng hiß╗çn tß║íi

```text
target_stock = ceil(sum(predicted_sales trong lead_time_days) + safety_stock)
suggested_order_qty = max(0, target_stock - on_hand)
```

Mß║╖c ─æß╗ïnh `lead_time_days=2`, `safety_stock=0`. ─É├óy l├á baseline minh hß╗ìa ─æß╗â API chß║íy v├á t├¡ch hß╗úp; ch╞░a thay thß║┐ ch├¡nh s├ích tß╗ôn kho do Role D thiß║┐t kß║┐. Nh├│m cß║ºn chß╗æt lead time, tß╗ôn an to├án v├á quy ╞░ß╗¢c sß╗▒ kiß╗çn tr╞░ß╗¢c khi b├ío c├ío ─æ├óy l├á ch├¡nh s├ích ch├¡nh thß╗⌐c.

## 8. Kiß╗âm thß╗¡

Chß║íy test phß║ºn E:

```powershell
python -m pytest tests/test_ledger.py tests/test_backend_api.py -q
```

Chß║íy to├án bß╗Ö test repository:

```powershell
python -m pytest -q
```

C├íc t├¼nh huß╗æng ─æ╞░ß╗úc kiß╗âm tra: nhß║¡p/xuß║Ñt l├ám thay ─æß╗òi tß╗ôn ─æ├║ng; giao dß╗ïch lß║╖p kh├┤ng cß╗Öng tß╗ôn hai lß║ºn; d├╣ng lß║íi ID vß╗¢i payload kh├íc bß╗ï tß╗½ chß╗æi; xuß║Ñt v╞░ß╗út tß╗ôn bß╗ï chß║╖n; quantity kh├┤ng hß╗úp lß╗ç bß╗ï tß╗½ chß╗æi; API forecast trß║ú 7 d├▓ng CSV hoß║╖c JSON mock c├│ nh├ún; chß║┐ ─æß╗Ö bß║»t buß╗Öc CSV trß║ú 503 khi thiß║┐u file; order suggestion t├¡nh theo baseline.

## 9. C├íc viß╗çc cß║ºn phß╗æi hß╗úp tr╞░ß╗¢c khi merge

- **C:** X├íc nhß║¡n schema `forecast_7d.csv`, t├¬n tr╞░ß╗¥ng ID mß║╖t h├áng, ├╜ ngh─⌐a `as_of_date` v├á `model_version`; xuß║Ñt file dß╗▒ b├ío thß║¡t.
- **D:** X├íc nhß║¡n ─æß║ºu v├áo/─æß║ºu ra cß║ºn d├╣ng cho m├┤ phß╗Ång; duyß╗çt hoß║╖c thay c├┤ng thß╗⌐c order suggestion, lead time, safety stock v├á xß╗¡ l├╜ ─æ╞ín ─æang chß╗¥.
- **F:** X├íc nhß║¡n JSON request/response trong `API_DRAFT.md`, t├¡ch hß╗úp dashboard v├á hiß╗ân thß╗ï r├╡ `is_mock=true` khi d├╣ng dß╗» liß╗çu demo.
- **Cß║ú nh├│m:** Review `INTERFACES.md`, chß║íy `python -m pytest -q`, x├íc nhß║¡n kh├┤ng commit CSV Kaggle, SQLite DB, `.env` hoß║╖c m├┤i tr╞░ß╗¥ng ß║úo.

## 10. Giß╗¢i hß║ín v├á trß║íng th├íi b├án giao

- Backend hiß╗çn l├á API tß╗æi thiß╗âu chß║íy local, ch╞░a c├│ ─æ─âng nhß║¡p, ph├ón quyß╗ün, audit log bß║úo mß║¡t, migration framework, backup/restore hoß║╖c triß╗ân khai production.
- Forecast API ─æß╗ìc file artifact cß╗ºa C khi c├│; nß║┐u ch╞░a c├│ th├¼ trß║ú dß╗» liß╗çu mock ─æ╞░ß╗úc gß║»n nh├ún. API ch╞░a gß╗ìi trß╗▒c tiß║┐p model object cß╗ºa C v├¼ repository gß╗æc ch╞░a c├│ giao diß╗çn inference ho├án chß╗ënh.
- Order suggestion l├á baseline, kh├┤ng phß║úi kß║┐t quß║ú m├┤ phß╗Ång ─æ├ú ─æ╞░ß╗úc D nghiß╗çm thu.
- Dß╗» liß╗çu tß╗ôn kho kh├┤ng ─æ╞░ß╗úc xem l├á tß╗ôn kho thß╗▒c tß║┐ cß╗ºa cß╗¡a h├áng.

**─Éiß╗üu kiß╗çn b├án giao ch├¡nh thß╗⌐c:** PR ─æ╞░ß╗úc review/merge; test phß║ºn E v├á to├án repo chß║íy ─æß║ít tr├¬n m├íy th├ánh vi├¬n; C cung cß║Ñp forecast artifact; F x├íc nhß║¡n UI gß╗ìi API; D v├á nh├│m duyß╗çt giß║ú ─æß╗ïnh ─æß╗ü xuß║Ñt ─æß║╖t h├áng.

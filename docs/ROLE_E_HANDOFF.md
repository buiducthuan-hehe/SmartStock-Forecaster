# SMARTSTOCK-FORECASTER ΓÇö ROLE E HANDOFF

> T├ái liß╗çu b├án giao kß╗╣ thuß║¡t cß╗ºa th├ánh vi├¬n **E ΓÇô Backend & sß╗ò kho tß╗æi thiß╗âu** cho **C (Forecast Modeling)**, **D (Inventory Simulation)** v├á **F (Frontend / Integration)**.
>
> **Trß║íng th├íi:** Backend mock v├á SQLite ledger ─æ├ú ─æ╞░ß╗úc triß╗ân khai trong bß║ún l├ám viß╗çc n├áy. JSON contract l├á bß║ún ─æß╗ü xuß║Ñt ─æß╗â C/D/F x├íc nhß║¡n; t├¡ch hß╗úp ─æß║ºu-cuß╗æi chß╗ë ho├án tß║Ñt sau khi C xuß║Ñt forecast thß║¡t, D duyß╗çt giß║ú ─æß╗ïnh ─æß║╖t h├áng v├á F kiß╗âm thß╗¡ giao diß╗çn.

## 1. Mß╗Ñc ─æ├¡ch v├á giß╗¢i hß║ín

E cung cß║Ñp API cho dß╗▒ b├ío 1ΓÇô7 ng├áy, tß╗ôn kho, lß╗ïch sß╗¡ giao dß╗ïch, nhß║¡pΓÇôxuß║Ñt c├│ idempotency v├á ─æß╗ü xuß║Ñt ─æß║╖t h├áng baseline. E kh├┤ng huß║Ñn luyß╗çn m├┤ h├¼nh, kh├┤ng quyß║┐t ─æß╗ïnh ch├¡nh s├ích m├┤ phß╗Ång cuß╗æi c├╣ng v├á kh├┤ng x├óy dashboard.

Kaggle `train.csv` chß╗ë c├│ doanh sß╗æ (`date`, `store`, `item`, `sales`), kh├┤ng c├│ tß╗ôn kho thß║¡t. V├¼ vß║¡y mß╗ìi giao dß╗ïch v├á tß╗ôn kho trong ledger l├á dß╗» liß╗çu m├┤ phß╗Ång/vß║¡n h├ánh do nh├│m nhß║¡p.

## 2. C├íc file v├á hß╗úp ─æß╗ông

- `smartstock/data/ledger.py`: SQLite ledger; atomic IN/OUT; chß╗æng giao dß╗ïch tr├╣ng; chß║╖n tß╗ôn ├óm.
- `backend/api.py`: FastAPI routes `/health`, `/forecast`, `/inventory`, `/transactions`, `/order-suggestion`.
- `backend/services.py`: adapter ─æß╗ìc forecast CSV cß╗ºa C hoß║╖c trß║ú JSON mock c├│ gß║»n nh├ún nß║┐u ch╞░a c├│ artifact.
- `tests/test_ledger.py`, `tests/test_backend_api.py`: test phß║ºn E.
- `docs/design/API_DRAFT.md`, `docs/design/INTERFACES.md`: API v├á data contract.
- Chi tiß║┐t quy tr├¼nh: `docs/ROLE_E_STEP1.md`.

Forecast artifact ╞░u ti├¬n c├íc cß╗Öt `item_id`, `forecast_date`, `predicted_sales`, `as_of_date`, `model_version`, l╞░u mß║╖c ─æß╗ïnh tß║íi `smartstock/data/processed/forecast_7d.csv` hoß║╖c ─æß║╖t biß║┐n `SMARTSTOCK_FORECAST_CSV`. Khi ch╞░a c├│ file, mode `auto` trß║ú JSON demo c├│ `is_mock=true`; d├╣ng mode `csv` ─æß╗â bß║»t buß╗Öc ─æß╗ìc file thß║¡t.

## 3. Chß║íy lß║íi

Mß║╖c ─æß╗ïnh mode `auto`: API d├╣ng CSV khi file c├│ mß║╖t, nß║┐u ch╞░a c├│ th├¼ trß║ú mß║½u JSON vß╗¢i `is_mock=true`. C├│ thß╗â ─æß║╖t `$env:SMARTSTOCK_FORECAST_MODE="csv"` ─æß╗â bß║»t buß╗Öc d├╣ng forecast thß║¡t hoß║╖c `mock` ─æß╗â lu├┤n chß║íy demo.

```powershell
python -m pip install -r requirements.txt
python -m uvicorn backend.api:app --reload
```

Swagger: `http://127.0.0.1:8000/docs`.

```powershell
python -m pytest tests/test_ledger.py tests/test_backend_api.py -q
python -m pytest -q
```

## 4. Quy tß║»c giao dß╗ïch

`POST /transactions` nhß║¡n `transaction_id`, `item_id`, `transaction_type` (`IN`/`OUT`), `quantity`, `note`. C├╣ng ID + payload kh├┤ng ghi lß║╖p; c├╣ng ID + payload kh├íc trß║ú 409; xuß║Ñt v╞░ß╗út tß╗ôn trß║ú 409. Tß╗ôn ─æ╞░ß╗úc t├¡nh tß╗½ tß╗òng IN trß╗½ OUT.

## 5. Viß╗çc cß║ºn x├íc nhß║¡n tr╞░ß╗¢c nghiß╗çm thu

- C x├íc nhß║¡n schema ─æß╗ü xuß║Ñt trong `INTERFACES.md` v├á xuß║Ñt forecast artifact thß║¡t.
- D x├íc nhß║¡n contract m├┤ phß╗Ång, chß╗æt lead time, safety stock v├á ch├¡nh s├ích ─æß║╖t h├áng.
- F x├íc nhß║¡n cß║Ñu tr├║c JSON v├á kiß╗âm thß╗¡ t├¡ch hß╗úp dashboard, bao gß╗ôm cß╗¥ `is_mock`.
- Nh├│m chß║íy to├án bß╗Ö pytest v├á review PR.

**Giß╗¢i hß║ín:** Ch╞░a c├│ authentication/authorization, production deployment, backup DB; forecast endpoint phß╗Ñ thuß╗Öc artifact cß╗ºa C; order suggestion hiß╗çn l├á baseline ─æ╞ín giß║ún, ch╞░a phß║úi ch├¡nh s├ích D nghiß╗çm thu.

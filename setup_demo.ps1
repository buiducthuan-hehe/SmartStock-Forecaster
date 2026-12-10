$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "===== SMARTSTOCK DEMO SETUP ====="

if (!(Test-Path ".venv/Scripts/python.exe")) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Venv failed" }
}

$py = "$PSScriptRoot/.venv/Scripts/python.exe"

& $py -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Python install failed" }

New-Item -ItemType Directory -Force smartstock/data/processed | Out-Null

Copy-Item demo_assets/*.csv smartstock/data/processed/ -Force

$env:SMARTSTOCK_LEDGER_DB = "$PSScriptRoot/smartstock/data/processed/inventory_demo.sqlite3"

@"
import os
from smartstock.data.ledger import InventoryLedger

ledger = InventoryLedger(os.environ["SMARTSTOCK_LEDGER_DB"])

for item in range(1, 21):
    if not ledger.list_transactions(item_id=item):
        ledger.add_transaction(
            transaction_id=f"demo-init-{item:03d}",
            item_id=item,
            transaction_type="IN",
            quantity=200 + item * 10,
            note="Initial simulated inventory",
        )

print("Inventory initialized")
"@ | & $py -

if ($LASTEXITCODE -ne 0) { throw "Ledger setup failed" }

Set-Location frontend

@"
VITE_API_BASE_URL=http://127.0.0.1:8001
VITE_DATA_MODE=api
"@ | Set-Content .env.local -Encoding ASCII

npm.cmd ci
if ($LASTEXITCODE -ne 0) { throw "NPM install failed" }

npm.cmd run build
if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }

Set-Location $PSScriptRoot

Write-Host "===== SETUP COMPLETED =====" -ForegroundColor Green

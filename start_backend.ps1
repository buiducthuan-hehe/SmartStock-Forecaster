$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:SMARTSTOCK_FORECAST_MODE = "csv"

$env:SMARTSTOCK_FORECAST_CSV = (Resolve-Path "smartstock/data/processed/role_c_forecast_7d.csv").Path

$env:SMARTSTOCK_LEDGER_DB = "$PSScriptRoot/smartstock/data/processed/inventory_demo.sqlite3"

& ".venv/Scripts/python.exe" -m uvicorn backend.api:app --host 127.0.0.1 --port 8001

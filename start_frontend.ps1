$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot/frontend"

npm.cmd run dev -- --port 5173 --strictPort

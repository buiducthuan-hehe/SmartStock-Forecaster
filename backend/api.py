"""FastAPI endpoints for forecasts, inventory and purchase suggestions."""
from __future__ import annotations

import math
import os
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware

from backend.services import ForecastService, ForecastUnavailableError
from smartstock.data.ledger import (
    IdempotencyConflictError,
    InsufficientStockError,
    InventoryLedger,
)

app = FastAPI(
    title="SmartStock Forecaster API",
    version="0.1.0",
    description=(
        "API tß╗æi thiß╗âu cho dß╗▒ b├ío nhu cß║ºu v├á sß╗ò kho. Doanh sß╗æ Kaggle kh├┤ng phß║úi tß╗ôn kho thß╗▒c; "
        "tß╗ôn kho v├á giao dß╗ïch ß╗ƒ ─æ├óy l├á dß╗» liß╗çu vß║¡n h├ánh/m├┤ phß╗Ång do nh├│m nhß║¡p."
    ),
)



app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_ledger() -> InventoryLedger:
    return InventoryLedger(os.getenv("SMARTSTOCK_LEDGER_DB") or None)


def get_forecast_service() -> ForecastService:
    return ForecastService(os.getenv("SMARTSTOCK_FORECAST_CSV") or None)


class TransactionRequest(BaseModel):
    transaction_id: str = Field(min_length=1, max_length=100, description="M├ú duy nhß║Ñt ─æß╗â chß╗æng ghi tr├╣ng")
    item_id: int = Field(gt=0)
    transaction_type: Literal["IN", "OUT"]
    quantity: int = Field(gt=0)
    note: str = Field(default="", max_length=500)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "smartstock-backend", "version": app.version}


@app.get("/inventory", tags=["inventory"])
def inventory(item_id: int | None = Query(default=None, gt=0), ledger: InventoryLedger = Depends(get_ledger)):
    return {"items": ledger.get_inventory(item_id)}


@app.get("/transactions", tags=["inventory"])
def transactions(
    item_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=100, ge=1, le=500),
    ledger: InventoryLedger = Depends(get_ledger),
):
    return {"transactions": ledger.list_transactions(item_id=item_id, limit=limit)}


@app.post("/transactions", tags=["inventory"], status_code=201)
def create_transaction(payload: TransactionRequest, ledger: InventoryLedger = Depends(get_ledger)):
    try:
        result = ledger.add_transaction(**payload.model_dump())
        return result.as_dict()
    except InsufficientStockError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except IdempotencyConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/forecast", tags=["forecast"])
def forecast(
    item_id: int = Query(gt=0),
    days: int = Query(default=7, ge=1, le=7),
    service: ForecastService = Depends(get_forecast_service),
):
    try:
        rows = service.get_forecast(item_id=item_id, days=days)
    except ForecastUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "item_id": item_id,
        "days": days,
        "source": rows[0]["source"],
        "is_mock": rows[0]["is_mock"],
        "forecast": rows,
    }


@app.get("/order-suggestion", tags=["inventory", "forecast"])
def order_suggestion(
    item_id: int = Query(gt=0),
    lead_time_days: int = Query(default=2, ge=1, le=7),
    safety_stock: int = Query(default=0, ge=0),
    ledger: InventoryLedger = Depends(get_ledger),
    service: ForecastService = Depends(get_forecast_service),
):
    try:
        rows = service.get_forecast(item_id=item_id, days=lead_time_days)
    except ForecastUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    on_hand = ledger.get_inventory(item_id)[0]["on_hand"]
    expected_demand = sum(row["predicted_sales"] for row in rows)
    target_stock = math.ceil(expected_demand + safety_stock)
    order_qty = max(0, target_stock - on_hand)
    return {
        "item_id": item_id,
        "on_hand": on_hand,
        "lead_time_days": lead_time_days,
        "expected_demand_during_lead_time": round(expected_demand, 3),
        "safety_stock": safety_stock,
        "target_stock": target_stock,
        "suggested_order_qty": order_qty,
        "forecast_source": rows[0]["source"],
        "is_mock": rows[0]["is_mock"],
        "basis": "sum(forecast during lead time) + safety_stock - on_hand; quantity floored at zero",
        "inventory_is_simulated": True,
    }


from backend.planning import router as planning_router
app.include_router(planning_router)

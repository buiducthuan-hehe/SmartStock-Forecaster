import pandas as pd
from fastapi.testclient import TestClient

from backend.api import app, get_forecast_service, get_ledger
from backend.services import ForecastService
from smartstock.data.ledger import InventoryLedger


def make_client(tmp_path):
    db = InventoryLedger(tmp_path / "api.sqlite3")
    forecast_path = tmp_path / "forecast.csv"
    pd.DataFrame({
        "item_id": [1] * 7,
        "forecast_date": pd.date_range("2026-11-15", periods=7).astype(str),
        "predicted_sales": [3, 4, 2, 3, 2, 1, 2],
        "as_of_date": ["2026-11-14"] * 7,
        "model_version": ["test-model"] * 7,
    }).to_csv(forecast_path, index=False)
    app.dependency_overrides[get_ledger] = lambda: db
    app.dependency_overrides[get_forecast_service] = lambda: ForecastService(forecast_path)
    return TestClient(app), db


def test_health_inventory_and_transactions(tmp_path):
    client, _ = make_client(tmp_path)
    assert client.get("/health").status_code == 200
    response = client.post("/transactions", json={
        "transaction_id": "api-in-1", "item_id": 1, "transaction_type": "IN", "quantity": 10
    })
    assert response.status_code == 201
    assert client.get("/inventory?item_id=1").json()["items"][0]["on_hand"] == 10
    app.dependency_overrides.clear()


def test_api_duplicate_and_conflicting_reuse(tmp_path):
    client, _ = make_client(tmp_path)
    payload = {"transaction_id": "once", "item_id": 1, "transaction_type": "IN", "quantity": 8}
    assert client.post("/transactions", json=payload).status_code == 201
    assert client.post("/transactions", json=payload).json()["duplicate"] is True
    changed = {**payload, "quantity": 9}
    assert client.post("/transactions", json=changed).status_code == 409
    assert client.get("/inventory?item_id=1").json()["items"][0]["on_hand"] == 8
    app.dependency_overrides.clear()


def test_forecast_and_order_suggestion(tmp_path):
    client, _ = make_client(tmp_path)
    client.post("/transactions", json={
        "transaction_id": "stock", "item_id": 1, "transaction_type": "IN", "quantity": 5
    })
    forecast = client.get("/forecast?item_id=1&days=7")
    assert forecast.status_code == 200
    assert len(forecast.json()["forecast"]) == 7
    suggestion = client.get("/order-suggestion?item_id=1&lead_time_days=2")
    assert suggestion.status_code == 200
    assert suggestion.json()["suggested_order_qty"] == 2
    app.dependency_overrides.clear()


def test_forecast_returns_labelled_mock_json_when_artifact_missing(tmp_path):
    client, _ = make_client(tmp_path)
    app.dependency_overrides[get_forecast_service] = lambda: ForecastService(
        tmp_path / "missing.csv", mode="auto"
    )
    response = client.get("/forecast?item_id=3&days=7")
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "mock"
    assert body["is_mock"] is True
    assert len(body["forecast"]) == 7
    assert body["forecast"][0]["item_id"] == 3
    assert body["forecast"][0]["model_version"] == "mock-demo-v1"
    app.dependency_overrides.clear()


def test_forecast_csv_mode_requires_role_c_artifact(tmp_path):
    client, _ = make_client(tmp_path)
    app.dependency_overrides[get_forecast_service] = lambda: ForecastService(
        tmp_path / "missing.csv", mode="csv"
    )
    response = client.get("/forecast?item_id=1&days=7")
    assert response.status_code == 503
    app.dependency_overrides.clear()

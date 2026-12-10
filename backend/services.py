"""Adapters between the HTTP API and forecast artifacts produced by role C.

For week-one integration, the service can return a clearly labelled deterministic
mock forecast when C's CSV has not been exported yet. Set
SMARTSTOCK_FORECAST_MODE=csv to require a real artifact, or =mock to force demo data.
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path
import pandas as pd


class ForecastUnavailableError(Exception):
    """A forecast artifact is missing or cannot satisfy the requested contract."""


class ForecastService:
    """Read role C's forecast CSV, with an explicitly labelled mock fallback.

    Preferred CSV columns: item_id, forecast_date, predicted_sales, as_of_date,
    model_version. Legacy columns date, item, horizon_day, forecast, model are
    also accepted (the optional horizon_day is not required by this adapter).
    """

    MOCK_VALUES = (3, 4, 2, 3, 2, 1, 2)

    def __init__(
        self,
        csv_path: str | Path | None = None,
        *,
        mode: str | None = None,
    ) -> None:
        if csv_path is None:
            csv_path = os.getenv("SMARTSTOCK_FORECAST_CSV")
        self.csv_path = Path(csv_path) if csv_path else (
            Path(__file__).resolve().parents[1]
            / "smartstock" / "data" / "processed" / "role_c_forecast_7d.csv"
        )
        self.mode = (mode or os.getenv("SMARTSTOCK_FORECAST_MODE", "auto")).strip().lower()
        if self.mode not in {"auto", "mock", "csv"}:
            raise ValueError("SMARTSTOCK_FORECAST_MODE must be auto, mock, or csv")

    def _mock_forecast(self, item_id: int, days: int) -> list[dict]:
        """Return sample JSON values for UI/API integration, never real predictions."""
        as_of = date.today()
        rows = []
        for offset in range(days):
            rows.append({
                "item_id": item_id,
                "forecast_date": (as_of + timedelta(days=offset + 1)).isoformat(),
                "predicted_sales": float(self.MOCK_VALUES[offset % len(self.MOCK_VALUES)]),
                "as_of_date": as_of.isoformat(),
                "model_version": "mock-demo-v1",
                "source": "mock",
                "is_mock": True,
            })
        return rows

    def _load_csv(self) -> pd.DataFrame:
        if not self.csv_path.exists():
            raise ForecastUnavailableError(
                f"Forecast file not found: {self.csv_path}. "
                "Role C must export forecast_7d.csv, or use SMARTSTOCK_FORECAST_MODE=mock for a demo."
            )
        try:
            df = pd.read_csv(self.csv_path)
        except Exception as exc:
            raise ForecastUnavailableError(f"Could not read forecast CSV: {exc}") from exc

        if {"item_id", "forecast_date", "predicted_sales"}.issubset(df.columns):
            out = df.copy()
        elif {"date", "item", "forecast"}.issubset(df.columns):
            out = df.rename(columns={
                "date": "forecast_date",
                "item": "item_id",
                "forecast": "predicted_sales",
            }).copy()
        else:
            raise ForecastUnavailableError(
                "Forecast CSV schema must contain item_id,forecast_date,predicted_sales "
                "or legacy date,item,forecast columns."
            )

        try:
            out["item_id"] = pd.to_numeric(out["item_id"], errors="raise").astype(int)
            out["forecast_date"] = pd.to_datetime(out["forecast_date"], errors="raise")
            out["predicted_sales"] = pd.to_numeric(out["predicted_sales"], errors="raise")
        except (TypeError, ValueError) as exc:
            raise ForecastUnavailableError(f"Forecast CSV contains invalid values: {exc}") from exc
        if "as_of_date" not in out:
            out["as_of_date"] = (
                out["origin_date"] if "origin_date" in out else ""
            )

        if "model_version" not in out:
            if "model_name" in out:
                out["model_version"] = out["model_name"]
            elif "model" in out:
                out["model_version"] = out["model"]
            else:
                out["model_version"] = "unspecified"
        if (out["item_id"] <= 0).any() or (out["predicted_sales"] < 0).any():
            raise ForecastUnavailableError("Forecast CSV has invalid item_id or negative predicted_sales.")
        if out.duplicated(["item_id", "forecast_date"]).any():
            raise ForecastUnavailableError("Forecast CSV has duplicate item_id/forecast_date rows.")
        out["source"] = "csv"
        out["is_mock"] = False
        return out

    def get_forecast(self, item_id: int, days: int = 7) -> list[dict]:
        if item_id <= 0:
            raise ValueError("item_id must be greater than zero")
        if not 1 <= days <= 7:
            raise ValueError("days must be between 1 and 7")

        if self.mode == "mock":
            return self._mock_forecast(item_id, days)

        if self.mode == "auto" and not self.csv_path.exists():
            return self._mock_forecast(item_id, days)

        df = self._load_csv()
        df = df[df["item_id"] == item_id].sort_values("forecast_date").head(days)
        if len(df) < days:
            raise ForecastUnavailableError(
                f"Expected {days} forecast rows for item {item_id}, found {len(df)}."
            )
        return [
            {
                "item_id": int(row.item_id),
                "forecast_date": row.forecast_date.date().isoformat(),
                "predicted_sales": float(row.predicted_sales),
                "as_of_date": str(row.as_of_date),
                "model_version": str(row.model_version),
                "source": str(row.source),
                "is_mock": bool(row.is_mock),
            }
            for row in df.itertuples(index=False)
        ]

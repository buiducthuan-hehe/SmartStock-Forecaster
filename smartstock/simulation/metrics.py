"""Tỷ lệ thiếu hàng, tồn kho bình quân, số lần đặt hàng (KPI mô phỏng, tính sau warm-up)."""
from __future__ import annotations

import math
from typing import Sequence


def compute_kpis(log: Sequence[dict], warmup: int = 0) -> dict:
    rows = list(log)[warmup:]
    if not rows:
        raise ValueError("không còn ngày nào sau warm-up để tính KPI")
    n = len(rows)
    total_demand = sum(r["demand"] for r in rows)
    total_served = sum(r["served"] for r in rows)
    total_lost = sum(r["lost"] for r in rows)
    stockout_days = sum(1 for r in rows if r["lost"] > 0)
    sum_on_hand = sum(r["on_hand_end"] for r in rows)
    return _derive({
        "n_days": n, "total_demand": total_demand, "total_served": total_served,
        "total_lost": total_lost, "stockout_days": stockout_days,
        "sum_on_hand": sum_on_hand,
        "n_orders": sum(1 for r in rows if r["order"] > 0),
        "total_ordered": sum(r["order"] for r in rows),
    })


def _derive(raw: dict) -> dict:
    n, dem = raw["n_days"], raw["total_demand"]
    avg_on_hand = raw["sum_on_hand"] / n
    mean_demand = dem / n
    return {
        **raw,
        "fill_rate": raw["total_served"] / dem if dem > 0 else 1.0,
        "stockout_day_rate": raw["stockout_days"] / n,
        "avg_on_hand": avg_on_hand,
        "days_of_stock": avg_on_hand / mean_demand if mean_demand > 0 else math.nan,
    }


def aggregate_kpis(kpis: Sequence[dict]) -> dict:
    """Gộp nhiều mặt hàng: cộng các tổng rồi tính lại tỷ lệ (có trọng số theo nhu cầu / item-day)."""
    if not kpis:
        raise ValueError("không có KPI để gộp")
    keys = ["n_days", "total_demand", "total_served", "total_lost",
            "stockout_days", "sum_on_hand", "n_orders", "total_ordered"]
    return _derive({k: sum(x[k] for x in kpis) for k in keys})

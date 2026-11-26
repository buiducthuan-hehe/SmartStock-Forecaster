"""Vòng lặp mô phỏng theo ngày (bán mất, lead time cố định).

Trình tự mỗi ngày t (khớp docs/design/SIMULATION_ASSUMPTIONS.md):
  1. Hàng đến      : đơn có ngày_đến == t cộng vào on_hand.
  2. Đặt hàng      : chính sách chỉ thấy demand[:t] (đến hết ngày t-1); đơn đến ngày t + L.
  3. Đáp ứng       : ActualSales_t = min(Demand_t, AvailableInventory_t);
                     LostSales_t   = max(0, Demand_t - AvailableInventory_t)  (mất luôn, không backorder).
  4. Cập nhật tồn  : on_hand -= served (tồn cuối ngày, dùng cho KPI).

Đây là MÔ PHỎNG: tồn kho, lead time là giả định, không phải dữ liệu thật.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol, Sequence

import numpy as np

from .. import config

# R: chu kỳ kiểm tra tồn (ngày). Vòng lặp kiểm tra MỖI NGÀY nên R = 1 cố định (nhóm đã chốt).
REVIEW_PERIOD_DAYS = 1
# Khoảng bảo vệ L + R ngày phải nằm trong horizon dự báo: L + R <= HORIZON_DAYS (7 ngày -> L <= 6 khi R = 1)
MAX_LEAD_TIME = config.HORIZON_DAYS - REVIEW_PERIOD_DAYS
DEFAULT_WARMUP_DAYS = 14  # chưa có trong config.py; đề xuất thêm nếu nhóm đồng ý


@dataclass(frozen=True)
class SimConfig:
    lead_time: int = config.LEAD_TIME_DAYS  # ngày, cố định (config.py)
    warmup: int = DEFAULT_WARMUP_DAYS        # số ngày đầu không tính vào KPI
    initial_stock: int = 0  # tồn đầu kỳ (không có đơn đang về)

    def __post_init__(self) -> None:
        if not 1 <= self.lead_time <= MAX_LEAD_TIME:
            raise ValueError(f"lead_time phải trong [1, {MAX_LEAD_TIME}]")
        if self.warmup < 0:
            raise ValueError("warmup không được âm")
        if self.initial_stock < 0:
            raise ValueError("initial_stock không được âm")


@dataclass(frozen=True)
class DayState:
    """Thông tin chính sách được phép nhìn thấy khi quyết định ngày t."""
    t: int
    on_hand: int          # sau khi nhận hàng của ngày t
    on_order: int         # tổng lượng đang về (chưa đến)
    history: np.ndarray   # demand[:t], chỉ đọc
    lead_time: int

    @property
    def protection_days(self) -> int:
        """Khoảng bảo vệ tồn kho L + R (ngày): mỗi đơn đặt ở ngày t phải phủ nhu cầu t … t+L+R-1."""
        return self.lead_time + REVIEW_PERIOD_DAYS

    @property
    def ip(self) -> int:
        """Vị thế tồn = tồn hiện có + hàng đang về."""
        return self.on_hand + self.on_order


class Policy(Protocol):
    name: str

    def decide(self, state: DayState) -> float:
        """Trả về lượng đặt (sẽ được làm tròn lên và cắt >= 0)."""


@dataclass
class SimResult:
    policy_name: str
    config: SimConfig
    start: int
    log: list

    def kpis(self) -> dict:
        from .metrics import compute_kpis
        return compute_kpis(self.log, self.config.warmup)

    def to_dataframe(self):
        """Log theo ngày dạng pandas.DataFrame (cho notebook/API/biểu đồ)."""
        import pandas as pd
        return pd.DataFrame(self.log).set_index("t")


def _validate_demand(demand: Sequence[float]) -> np.ndarray:
    d = np.asarray(demand, dtype=float)
    if d.ndim != 1 or d.size == 0:
        raise ValueError("demand phải là chuỗi 1 chiều, không rỗng")
    if not np.all(np.isfinite(d)):
        raise ValueError("demand chứa NaN/inf")
    if np.any(d < 0):
        raise ValueError("demand chứa giá trị âm")
    if not np.all(d == np.floor(d)):
        raise ValueError("demand phải là số nguyên đơn vị")
    d = d.astype(np.int64)
    d.setflags(write=False)  # slice của mảng này cũng chỉ đọc
    return d


def to_order_qty(x: float) -> int:
    """Làm tròn lên thành số nguyên, không âm; từ chối NaN."""
    x = float(x)
    if math.isnan(x):
        raise ValueError("chính sách trả về NaN")
    return max(0, math.ceil(x - 1e-9))


def _iso(x) -> str:
    return str(x)[:10]  # Timestamp / date / datetime64 -> 'YYYY-MM-DD'


def simulate(demand: Sequence[float], policy: Policy,
             config: SimConfig | None = None, start: int = 0,
             dates: Sequence | None = None) -> SimResult:
    """Chạy mô phỏng từ ngày `start` đến hết chuỗi `demand`.

    `demand[:start]` (ví dụ tập Train) chỉ làm lịch sử cho chính sách.
    `dates` (tùy chọn, cùng độ dài `demand`): nếu có, log có thêm cột `date` (dùng cho bảng đầu ra theo
    docs/design/INTERFACES.md).
    """
    config = config or SimConfig()
    d = _validate_demand(demand)
    if not 0 <= start < len(d):
        raise ValueError("start ngoài phạm vi")
    if dates is not None and len(dates) != len(d):
        raise ValueError("dates phải cùng độ dài demand")

    L = config.lead_time
    on_hand = int(config.initial_stock)
    pipeline: dict = {}  # ngày_đến -> số lượng
    log: list = []

    for t in range(start, len(d)):
        arrived = pipeline.pop(t, 0)                        # 1. hàng đến
        on_hand += arrived
        on_order = sum(pipeline.values())
        state = DayState(t=t, on_hand=on_hand, on_order=on_order,
                         history=d[:t], lead_time=L)

        order = to_order_qty(policy.decide(state))          # 2. đặt hàng
        if order > 0:
            pipeline[t + L] = pipeline.get(t + L, 0) + order

        demand_t = int(d[t])                                # 3. đáp ứng
        served = min(on_hand, demand_t)            # ActualSales_t = min(Demand_t, AvailableInventory_t)
        lost = max(0, demand_t - on_hand)          # LostSales_t = max(0, Demand_t - AvailableInventory_t)
        on_hand_start = on_hand
        on_hand -= served                                   # 4. cập nhật tồn

        log.append({
            "t": t, **({"date": _iso(dates[t])} if dates is not None else {}), "demand": demand_t, "arrived": arrived,
            "on_hand_start": on_hand_start, "order": order,
            "served": served, "lost": lost, "on_hand_end": on_hand,
            "on_order_end": sum(pipeline.values()),
        })

    return SimResult(policy_name=getattr(policy, "name", type(policy).__name__),
                     config=config, start=start, log=log)

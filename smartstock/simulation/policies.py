"""Chính sách đặt hàng: theo ngưỡng (baseline) và theo dự báo (kèm Oracle để tham chiếu),
cùng các hàm ước lượng tham số từ dữ liệu quá khứ (Train/Validation)."""
from __future__ import annotations

import math
from typing import Callable, Sequence

import numpy as np

from .. import config
from .simulator import REVIEW_PERIOD_DAYS, DayState, to_order_qty

DEFAULT_Z = config.SAFETY_Z

# provider nhận lịch sử (chỉ đến ngày t-1) và trả dự báo cho t, t+1, ...
ForecastProvider = Callable[[np.ndarray], Sequence[float]]


def safety_stock(sigma: float, lead_time: int, z: float = DEFAULT_Z) -> int:
    """SS = ceil(z × σ × √(L + R)), R = REVIEW_PERIOD_DAYS = 1."""
    if sigma < 0 or z < 0:
        raise ValueError("sigma và z phải không âm")
    return math.ceil(z * sigma * math.sqrt(lead_time + REVIEW_PERIOD_DAYS) - 1e-9)


class FixedThresholdPolicy:
    """Baseline (s, Q): nếu IP_t <= s thì đặt cố định Q, ngược lại không đặt."""

    def __init__(self, s: int, q: int, name: str = "fixed_threshold", ss_fixed: int | None = None):
        if s < 0 or q <= 0:
            raise ValueError("cần s >= 0 và Q > 0")
        self.s, self.q, self.name = int(s), int(q), name
        self.ss_fixed = None if ss_fixed is None else int(ss_fixed)   # tồn an toàn cố định đã dùng để tính s

    @classmethod
    def from_train(cls, train_demand: Sequence[float], lead_time: int,
                   z: float = DEFAULT_Z, order_days: int = 7) -> "FixedThresholdPolicy":
        """s = ceil(D̄_train × (L + 1)) + SS_fixed;  Q = ceil(D̄_train × 7).  Chỉ dùng Train, tính một lần rồi đóng băng.

        SS_fixed = tồn an toàn CỐ ĐỊNH, xác định trước từ Train: ceil(z × σ_nhu_cầu_Train × √(L + R)),
        σ_nhu_cầu_Train là độ lệch chuẩn nhu cầu theo ngày của Train. Không đổi trong suốt mô phỏng.
        """
        x = np.asarray(train_demand, dtype=float)
        if x.size < 2:
            raise ValueError("cần ít nhất 2 ngày Train")
        mean, std = float(x.mean()), float(x.std(ddof=1))
        ss_fixed = safety_stock(std, lead_time, z)
        s = math.ceil(mean * (lead_time + REVIEW_PERIOD_DAYS) - 1e-9) + ss_fixed   # L + R = L + 1
        q = max(1, math.ceil(mean * order_days - 1e-9))
        return cls(s=s, q=q, ss_fixed=ss_fixed)

    def decide(self, state: DayState) -> float:
        return self.q if state.ip <= self.s else 0


class ForecastPolicy:
    """Đặt theo dự báo: Target_t = Σ Forecast_(t+k) + SS với k = 0 … L+R-1 (L=2, R=1 -> k = 0,1,2);
    OrderQty_t = max(0, ceil(Target_t - IP_t)), IP_t = OnHand_t + OnOrder_t.
    Làm tròn LÊN thành số nguyên đơn vị (không đặt thiếu); kết quả luôn là số nguyên >= 0."""

    def __init__(self, provider: ForecastProvider, sigma: float, z: float = DEFAULT_Z,
                 name: str = "forecast"):
        self.provider, self.sigma, self.z, self.name = provider, float(sigma), float(z), name
        self.n_clipped = 0  # số dự báo âm đã bị cắt về 0

    def decide(self, state: DayState) -> float:
        need = state.protection_days
        f = np.asarray(self.provider(state.history), dtype=float)
        if f.ndim != 1 or f.size < need:
            raise ValueError(f"dự báo cần ít nhất {need} ngày, nhận {f.size}")
        f = f[:need]
        if not np.all(np.isfinite(f)):
            raise ValueError("dự báo chứa NaN/inf")
        self.n_clipped += int((f < 0).sum())
        target = float(np.clip(f, 0, None).sum()) + safety_stock(self.sigma, state.lead_time, self.z)
        return float(to_order_qty(target - state.ip))   # max(0, ceil(Target_t - IP_t))


class OraclePolicy:
    """Cận trên để phân tích: dùng nhu cầu thật làm dự báo, SS = 0. KHÔNG phải phương án triển khai."""

    def __init__(self, demand: Sequence[float], name: str = "oracle"):
        self.demand, self.name = np.asarray(demand, dtype=float), name

    def decide(self, state: DayState) -> float:
        t, need = state.t, state.protection_days
        target = float(self.demand[t:t + need].sum())
        return float(to_order_qty(target - state.ip))


# --- Ước lượng tham số từ quá khứ (không nhìn tương lai) ---


def initial_stock_from_train(train_demand: Sequence[float], lead_time: int) -> int:
    """I0 = ceil(nhu cầu TB Train × (L + R)), R = 1 ngày (chu kỳ kiểm tra)."""
    x = np.asarray(train_demand, dtype=float)
    if x.size == 0:
        raise ValueError("Train rỗng")
    return math.ceil(float(x.mean()) * (lead_time + REVIEW_PERIOD_DAYS) - 1e-9)


def estimate_forecast_sigma(demand: Sequence[float],
                            provider: Callable[[np.ndarray], Sequence[float]],
                            start: int, end: int) -> float:
    """Độ lệch chuẩn sai số dự báo 1 ngày (actual - f[0]) với t trong [start, end).

    Mỗi ngày t, provider chỉ nhận demand[:t].
    """
    d = np.asarray(demand, dtype=float)
    if not 0 < start < end <= len(d) or end - start < 2:
        raise ValueError("khoảng ước lượng sigma không hợp lệ (cần >= 2 ngày)")
    errs = [d[t] - float(np.asarray(provider(d[:t]))[0]) for t in range(start, end)]
    return float(np.std(errs, ddof=1))
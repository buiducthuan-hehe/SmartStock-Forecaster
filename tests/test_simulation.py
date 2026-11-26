"""Kiểm thử mô phỏng tồn kho (smartstock/simulation: simulator, metrics, policies).

File này CHỈ phụ thuộc vào: smartstock.simulation, smartstock/config.py và (tùy chọn) train.csv.
Không cần sample_data.py, synthetic.py hay các module khác.
"""
import math

import numpy as np
import pandas as pd
import pytest

from smartstock.simulation import (FixedThresholdPolicy, ForecastPolicy, OraclePolicy,
                                   SimConfig, aggregate_kpis, compute_kpis, simulate)
from smartstock.simulation.simulator import DayState

WEEKLY = np.array([0.80, 0.85, 0.90, 1.00, 1.15, 1.30, 1.20])


def make_sample_demand(n_days, base=20.0, seed=0):
    """Nhu cầu Poisson có mùa vụ theo tuần, tự sinh trong file test."""
    rng = np.random.default_rng(seed)
    return rng.poisson(base * WEEKLY[np.arange(n_days) % 7]).astype(np.int64)


def seasonal_naive_provider(history):
    """Dự báo 7 ngày = 7 ngày gần nhất lặp lại (cùng thứ tuần trước). Chỉ dùng để thử mô phỏng."""
    h = np.asarray(history, dtype=float)
    if h.size == 0:
        return np.zeros(7)
    if h.size < 7:
        return np.full(7, h.mean())
    return h[-7:].copy()


class OrderOnce:
    """Đặt `qty` đúng một lần ở ngày `day`."""
    name = "once"

    def __init__(self, day, qty):
        self.day, self.qty = day, qty

    def decide(self, state):
        return self.qty if state.t == self.day else 0


def _const_provider(v):
    return lambda history: [v] * 7


def test_hand_example_matches_doc():
    # L=2, nhu cầu 10/ngày, tồn đầu 30, order-up-to 30 (dự báo 10, sigma 0)
    cfg = SimConfig(lead_time=2, warmup=0, initial_stock=30)
    res = simulate([10] * 5, ForecastPolicy(_const_provider(10), sigma=0), cfg)
    assert [r["on_hand_end"] for r in res.log] == [20, 10, 0, 0, 0]
    assert [r["order"] for r in res.log] == [0, 10, 10, 10, 10]
    assert [r["arrived"] for r in res.log] == [0, 0, 0, 10, 10]
    assert sum(r["lost"] for r in res.log) == 0


def test_stock_never_negative_with_huge_demand():
    d = [1000] * 20
    res = simulate(d, FixedThresholdPolicy(s=5, q=10), SimConfig(warmup=0, initial_stock=3))
    assert all(r["on_hand_end"] >= 0 for r in res.log)
    assert sum(r["lost"] for r in res.log) > 0


@pytest.mark.parametrize("L", [1, 2, 3])
def test_no_receipt_before_lead_time_and_only_once(L):
    res = simulate([0] * 10, OrderOnce(day=1, qty=7), SimConfig(lead_time=L, warmup=0))
    arrivals = {r["t"]: r["arrived"] for r in res.log if r["arrived"]}
    assert arrivals == {1 + L: 7}
    assert res.log[-1]["on_hand_end"] == 7


def test_inventory_conservation_and_demand_split():
    d = make_sample_demand(120, base=20, seed=3)
    cfg = SimConfig(warmup=0, initial_stock=50)
    res = simulate(d, FixedThresholdPolicy(s=60, q=140), cfg)
    assert all(r["served"] + r["lost"] == r["demand"] for r in res.log)
    total_in = sum(r["arrived"] for r in res.log)
    total_out = sum(r["served"] for r in res.log)
    assert cfg.initial_stock + total_in - total_out == res.log[-1]["on_hand_end"]


def test_no_look_ahead_for_non_oracle_policy():
    d = make_sample_demand(80, base=15, seed=1)
    seen = []

    def provider(history):
        seen.append(len(history))
        return seasonal_naive_provider(history)

    cfg = SimConfig(warmup=0, initial_stock=40)
    simulate(d, ForecastPolicy(provider, sigma=3), cfg)
    assert seen == list(range(80))  # ngày t chỉ thấy đúng t phần tử lịch sử

    d2 = d.copy()
    d2[40:] = 999  # đổi tương lai từ ngày 40
    r1 = simulate(d, ForecastPolicy(seasonal_naive_provider, sigma=3), cfg)
    r2 = simulate(d2, ForecastPolicy(seasonal_naive_provider, sigma=3), cfg)
    assert [r["order"] for r in r1.log[:41]] == [r["order"] for r in r2.log[:41]]


def test_history_is_read_only():
    class Tamper:
        name = "tamper"

        def decide(self, state):
            state.history[...] = 0
            return 0

    with pytest.raises(ValueError):
        simulate([5, 5, 5], Tamper(), SimConfig(warmup=0))


def test_oracle_zero_ss_gives_full_fill():
    L = 2
    d = make_sample_demand(100, base=20, seed=5)
    cfg = SimConfig(lead_time=L, warmup=0, initial_stock=int(d[:L + 1].sum()))
    res = simulate(d, OraclePolicy(d), cfg)
    assert compute_kpis(res.log)["fill_rate"] == 1.0


def test_fixed_threshold_rule():
    p = FixedThresholdPolicy(s=10, q=25)
    mk = lambda oh, oo: DayState(t=0, on_hand=oh, on_order=oo, history=np.array([]), lead_time=2)
    assert p.decide(mk(4, 6)) == 25      # IP = 10 <= s
    assert p.decide(mk(4, 7)) == 0       # IP = 11 > s


def test_fixed_from_train_uses_formula():
    train = [10, 10, 10, 10]  # mean 10, std 0 -> SS 0
    p = FixedThresholdPolicy.from_train(train, lead_time=2)
    assert (p.s, p.q) == (30, 70)


def test_negative_forecast_is_clipped_and_counted():
    pol = ForecastPolicy(lambda h: [-5, -5, -5, 0, 0, 0, 0], sigma=0)
    res = simulate([1, 1, 1], pol, SimConfig(warmup=0, initial_stock=5))
    assert all(r["order"] == 0 for r in res.log)
    assert pol.n_clipped == 9  # 3 ngày x 3 giá trị âm


def test_safety_stock_formula():
    from smartstock.simulation import safety_stock
    assert safety_stock(4.0, 2, 1.65) == math.ceil(1.65 * 4.0 * math.sqrt(3))


def test_kpi_excludes_warmup():
    log = [dict(t=i, demand=10, served=0 if i < 2 else 10, lost=10 if i < 2 else 0,
                on_hand_end=5, order=0) for i in range(6)]
    k = compute_kpis(log, warmup=2)
    assert k["fill_rate"] == 1.0 and k["stockout_day_rate"] == 0 and k["n_days"] == 4
    agg = aggregate_kpis([k, k])
    assert agg["n_days"] == 8 and agg["fill_rate"] == 1.0


@pytest.mark.parametrize("bad", [[-1, 2], [1.5, 2], [float("nan"), 1], []])
def test_invalid_demand_rejected(bad):
    with pytest.raises(ValueError):
        simulate(bad, FixedThresholdPolicy(1, 1), SimConfig(warmup=0))


def test_invalid_config_rejected():
    for kw in ({"lead_time": 0}, {"lead_time": 7}, {"warmup": -1}, {"initial_stock": -1}):
        with pytest.raises(ValueError):
            SimConfig(**kw)


def test_forecast_too_short_rejected():
    pol = ForecastPolicy(lambda h: [1.0], sigma=0)  # L=2 cần 3 ngày
    with pytest.raises(ValueError):
        simulate([1, 1], pol, SimConfig(warmup=0))


def test_defaults_follow_config():
    from smartstock import config
    from smartstock.simulation.policies import DEFAULT_Z
    from smartstock.simulation.simulator import MAX_LEAD_TIME
    assert SimConfig().lead_time == config.LEAD_TIME_DAYS
    assert DEFAULT_Z == config.SAFETY_Z
    assert MAX_LEAD_TIME == config.HORIZON_DAYS - 1


def test_to_dataframe_matches_log():
    pytest.importorskip("pandas")
    res = simulate([3, 4, 5], FixedThresholdPolicy(1, 5), SimConfig(warmup=0, initial_stock=2))
    df = res.to_dataframe()
    assert list(df.index) == [0, 1, 2]
    assert df["demand"].tolist() == [3, 4, 5]
    assert (df["on_hand_end"] >= 0).all()


# ---------- công thức nhóm đã chốt (L = 2, R = 1) ----------
def test_team_formula_initial_stock_ceil_mean_times_L_plus_R():
    from smartstock.simulation import initial_stock_from_train
    assert initial_stock_from_train([10, 11, 12, 10], lead_time=2) == math.ceil(10.75 * 3)   # D̄_train × (L + R)


def test_team_formula_lost_sales_and_actual_sales():
    # AvailableInventory = 8 (tồn đầu), Demand = 13 -> Actual = 8, Lost = 5 (bán mất, không nợ đơn)
    res = simulate([13, 2, 0], OrderOnce(day=99, qty=0), SimConfig(warmup=0, initial_stock=8))
    assert (res.log[0]["served"], res.log[0]["lost"], res.log[0]["on_hand_end"]) == (8, 5, 0)
    # ngày 2 hết hàng: Actual = min(2, 0) = 0, Lost = max(0, 2 - 0) = 2; phần mất của ngày 1 không dồn sang
    assert (res.log[1]["served"], res.log[1]["lost"]) == (0, 2)
    assert (res.log[2]["served"], res.log[2]["lost"]) == (0, 0)


def test_team_formula_target_and_order_qty():
    # Target = Σ_{k=0..2} Forecast + SS; SS = ceil(1,65 × 2 × √3) = 6; Σ = 10 + 12 + 14 = 36 (bỏ qua dự báo ngày thứ 4+)
    pol = ForecastPolicy(lambda h: [10, 12, 14, 999, 999, 999, 999], sigma=2.0, z=1.65)
    mk = lambda oh, oo: DayState(t=0, on_hand=oh, on_order=oo, history=np.array([]), lead_time=2)
    assert pol.decide(mk(10, 5)) == 36 + 6 - 15          # OrderQty = Target - IP = 27
    assert pol.decide(mk(40, 5)) == 0                    # IP > Target -> max(0, ...) = 0


def test_team_formula_baseline_s_and_q():
    from smartstock.simulation import safety_stock
    train = [8, 10, 12, 10, 9, 11]                        # D̄ = 10, σ nhu cầu = std mẫu
    p = FixedThresholdPolicy.from_train(train, lead_time=2, z=1.65)
    sd = float(np.std(train, ddof=1))
    assert p.ss_fixed == safety_stock(sd, 2, 1.65)                        # SS_fixed cố định, tính từ Train
    assert p.s == math.ceil(10 * (2 + 1)) + p.ss_fixed                    # s = ceil(D̄ × (L+1)) + SS_fixed
    assert p.q == math.ceil(10 * 7)                                        # Q = ceil(D̄ × 7)


def test_order_qty_is_rounded_up_to_integer_units():
    # Σ forecast = 10,2 + 12,3 + 14,1 = 36,6; SS = ceil(1,65 × 2 × √3) = 6 -> Target = 42,6; IP = 15 -> 27,6 -> đặt 28
    pol = ForecastPolicy(lambda h: [10.2, 12.3, 14.1, 0, 0, 0, 0], sigma=2.0, z=1.65)
    mk = lambda oh, oo: DayState(t=0, on_hand=oh, on_order=oo, history=np.array([]), lead_time=2)
    q = pol.decide(mk(10, 5))
    assert q == 28 and float(q).is_integer()
    assert pol.decide(mk(37, 6)) == 0            # IP = 43 > Target = 42,6 -> max(0, ceil(-0,4)) = 0
    assert pol.decide(mk(36, 6)) == 1            # Target - IP = 0,6 -> ceil = 1
    res = simulate([5] * 6, pol, SimConfig(warmup=0, initial_stock=0))
    assert all(isinstance(r["order"], int) and r["order"] >= 0 for r in res.log)



# =====================================================================================
# KIỂM THỬ TRÊN DỮ LIỆU THẬT (train.csv của Kaggle)
# Tự BỎ QUA (skip) nếu không tìm thấy train.csv. Tìm file theo thứ tự:
#   1) biến môi trường SMARTSTOCK_TRAIN_CSV
#   2) smartstock/data/raw_data/train.csv (theo README)
# Chỉ đọc trực tiếp bằng pandas, không qua module dữ liệu nào khác. Chỉ dùng Train + Validation:
# doanh số sau ngày cuối Validation không bao giờ được đưa vào mô phỏng.
# =====================================================================================
import os
from pathlib import Path
from types import SimpleNamespace

REAL_STORE = 1
REAL_ITEMS = [1, 2, 3, 4, 5]      # đủ nhanh để chạy mỗi lần; đổi nếu muốn phủ rộng hơn
REPO_ROOT = Path(__file__).resolve().parents[1]


def _real_csv():
    p = Path(os.environ.get("SMARTSTOCK_TRAIN_CSV", REPO_ROOT / "smartstock" / "data" / "raw_data" / "train.csv"))
    return p if p.exists() else None


needs_real_data = pytest.mark.skipif(
    _real_csv() is None,
    reason="không có train.csv: đặt vào smartstock/data/raw_data/train.csv hoặc đặt biến SMARTSTOCK_TRAIN_CSV")


@pytest.fixture(scope="module")
def real():
    """Đọc train.csv MỘT lần, giữ lại chuỗi của REAL_STORE/REAL_ITEMS. Mốc chia lấy từ config nếu có."""
    from smartstock import config
    df = pd.read_csv(_real_csv(), usecols=["date", "store", "item", "sales"], parse_dates=["date"])
    df = df[(df["store"] == REAL_STORE) & df["item"].isin(REAL_ITEMS)]
    series = {int(i): g.sort_values("date").set_index("date")["sales"] for i, g in df.groupby("item")}
    return SimpleNamespace(
        series=series,
        train_end=pd.Timestamp(getattr(config, "TRAIN_END_DATE", "2016-12-31")),
        val_end=pd.Timestamp(getattr(config, "VAL_END_DATE", "2017-06-30")))


def _val_arrays(real, item):
    """(nhu cầu đến hết val_end, ngày, số ngày Train, số ngày đến hết Validation). Test bị cắt bỏ ngay từ đầu."""
    s = real.series[item].loc[:real.val_end]
    return s.to_numpy(), s.index, int((s.index <= real.train_end).sum()), len(s)


def _policies(train, demand, n_train, n_end, L=2):
    from smartstock.simulation import estimate_forecast_sigma
    sigma = estimate_forecast_sigma(demand, seasonal_naive_provider, n_train, n_end)   # σ trên Validation
    return {"fixed": FixedThresholdPolicy.from_train(train, L),
            "forecast": ForecastPolicy(seasonal_naive_provider, sigma=sigma),
            "oracle": OraclePolicy(demand)}


@needs_real_data
def test_real_data_scope_is_clean_and_splittable(real):
    assert sorted(real.series) == REAL_ITEMS
    assert real.train_end < real.val_end
    for item, s in real.series.items():
        assert s.index.is_unique and s.index.is_monotonic_increasing
        assert len(pd.date_range(s.index.min(), s.index.max(), freq="D")) == len(s)   # liên tục từng ngày
        assert (s >= 0).all() and (s == s.round()).all()                              # số nguyên không âm
        assert s.index.min() <= real.train_end < real.val_end < s.index.max()         # đủ Train, Validation và Test


@needs_real_data
@pytest.mark.parametrize("item", REAL_ITEMS)
def test_real_data_invariants_for_every_policy(real, item):
    from smartstock.simulation import initial_stock_from_train
    L = 2
    demand, dates, n_train, n_end = _val_arrays(real, item)
    train = demand[:n_train]
    cfg = SimConfig(lead_time=L, warmup=14, initial_stock=initial_stock_from_train(train, L))
    for name, pol in _policies(train, demand, n_train, n_end, L).items():
        res = simulate(demand, pol, cfg, start=n_train, dates=dates)
        log = res.log
        assert len(log) == n_end - n_train, name
        assert all(r["on_hand_end"] >= 0 for r in log), name
        assert all(r["served"] + r["lost"] == r["demand"] for r in log), name
        assert all(isinstance(r["order"], int) and r["order"] >= 0 for r in log), name
        # bảo toàn tồn: tồn đầu + hàng nhận − bán = tồn cuối
        assert cfg.initial_stock + sum(r["arrived"] for r in log) - sum(r["served"] for r in log) \
            == log[-1]["on_hand_end"], name
        # hàng nhận đúng bằng đơn đặt cách đó L ngày (không nhận trước lead time, không nhận hai lần)
        ordered = {r["t"]: r["order"] for r in log}
        for r in log:
            assert r["arrived"] == ordered.get(r["t"] - L, 0), (name, r["t"])


@needs_real_data
def test_real_data_policies_are_sane_not_tuned(real):
    """Kiểm tra hợp lý, KHÔNG phải khẳng định chính sách nào tốt hơn (tham số baseline chưa dò trên Validation)."""
    from smartstock.simulation import initial_stock_from_train
    L, kp = 2, {"fixed": [], "forecast": [], "oracle": []}
    for item in REAL_ITEMS:
        demand, dates, n_train, n_end = _val_arrays(real, item)
        train = demand[:n_train]
        cfg = SimConfig(lead_time=L, warmup=14, initial_stock=initial_stock_from_train(train, L))
        for name, pol in _policies(train, demand, n_train, n_end, L).items():
            kp[name].append(simulate(demand, pol, cfg, start=n_train).kpis())
    agg = {k: aggregate_kpis(v) for k, v in kp.items()}
    assert agg["oracle"]["fill_rate"] >= 0.999                   # cận trên: gần như không thiếu hàng
    assert 0.9 < agg["fixed"]["fill_rate"] <= 1.0
    assert 0.9 < agg["forecast"]["fill_rate"] <= 1.0
    assert agg["oracle"]["avg_on_hand"] <= agg["forecast"]["avg_on_hand"]   # oracle không giữ nhiều tồn hơn


@needs_real_data
@pytest.mark.parametrize("item", REAL_ITEMS[:2])
def test_real_data_validation_days_do_not_depend_on_later_data(real, item):
    """Thay doanh số SAU Validation bằng giá trị lạ (9999, không dùng số Test thật): các ngày Validation phải
    cho đúng cùng quyết định, tức chính sách (trừ Oracle) không nhìn thấy tương lai."""
    from smartstock.simulation import initial_stock_from_train
    L = 2
    demand, dates, n_train, n_end = _val_arrays(real, item)
    train = demand[:n_train]
    full = real.series[item]
    masked = full.where(full.index <= real.val_end, 9999).to_numpy()      # dài hơn demand, phần sau là giá trị lạ
    cfg = SimConfig(lead_time=L, warmup=14, initial_stock=initial_stock_from_train(train, L))
    for name in ("fixed", "forecast"):
        a = simulate(demand, _policies(train, demand, n_train, n_end, L)[name], cfg, start=n_train).log
        b = simulate(masked, _policies(train, demand, n_train, n_end, L)[name], cfg, start=n_train).log
        assert a == b[:len(a)], name
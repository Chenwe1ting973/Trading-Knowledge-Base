"""
《海龟交易法则（珍藏版）》量化实战引擎
覆盖：
1. 真实波动幅度 TR 与海龟 20 日指数加权 N 值（ATR）
2. 原版海龟头寸规模公式（Unit = 1% 账户 / 美元波动率）+ 合约/高倍逐仓风控模式
3. 账户回撤 10% -> 名义规模缩减 20% 生存防破产调整法则
4. 系统 1（20日突破 / 10日退出 + 上次盈利过滤）与系统 2（55日突破 / 20日退出）
5. 0.5N 金字塔加仓计划表（最多 4 单位）与经典 2N 止损 / 双重损失 0.5N 止损对比
6. 优势比率（E-Ratio）、CAGR%、MAR、夏普、回归年度回报率（RAR%）与稳健风险回报比（R-Cubed）
"""

import math
from typing import List, Dict, Any, Optional


def calc_true_ranges(bars: List[Dict[str, float]]) -> List[float]:
    trs = []
    for i, b in enumerate(bars):
        h, l = float(b["high"]), float(b["low"])
        if i == 0:
            trs.append(h - l)
        else:
            pc = float(bars[i - 1]["close"])
            trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return trs


def calc_turtle_n_series(bars: List[Dict[str, float]], period: int = 20) -> List[Optional[float]]:
    """原版海龟 N 值公式: N = ((period - 1) * PDN + TR) / period"""
    trs = calc_true_ranges(bars)
    n_vals: List[Optional[float]] = [None] * len(bars)
    if len(bars) < period:
        return n_vals
    cur_n = sum(trs[:period]) / period
    n_vals[period - 1] = cur_n
    for i in range(period, len(bars)):
        cur_n = ((period - 1) * cur_n + trs[i]) / period
        n_vals[i] = cur_n
    return n_vals


def calc_turtle_position(
    account_equity: float,
    entry_price: float,
    n_value: float,
    direction: str = "long",
    risk_pct_per_unit: float = 0.01,
    stop_n_mult: float = 2.0,
    dollars_per_point: float = 1.0,
    leverage: float = 1.0,
    drawdown_pct: float = 0.0,
    max_units: int = 4,
    add_step_n: float = 0.5,
) -> Dict[str, Any]:
    """
    计算原版海龟 N 值头寸规模 + 合约逐仓风险 + 4 单位金字塔加仓计划表。
    支持：
    - 股票/碎股（dollars_per_point=1, leverage=1）
    - 期货（dollars_per_point=合约乘数）
    - 高倍逐仓合约（leverage=10/20，自动校验 2N 止损是否超过强平距离！）
    """
    # 海龟生存缩减法则：每回撤 10%，交易名义账户缩减 20%
    dd_steps = int(max(0.0, drawdown_pct) // 10.0)
    effective_equity = account_equity * (0.8 ** dd_steps)

    dollar_vol = n_value * dollars_per_point
    risk_budget_1n = effective_equity * risk_pct_per_unit
    # 原版规则：1 单位让 1N 波动 = 1% 账户（2N 止损 = 2% 账户）
    # 若用户自定义 stop_n_mult（如 0.5N 双重损失或紧止损），给出两种对照
    raw_unit_qty = risk_budget_1n / dollar_vol if dollar_vol > 0 else 0.0
    notional_1u = raw_unit_qty * entry_price * dollars_per_point
    stop_dist = stop_n_mult * n_value
    stop_pct = (stop_dist / entry_price) * 100.0 if entry_price > 0 else 0.0
    risk_per_unit_at_stop = raw_unit_qty * stop_dist * dollars_per_point

    # 合约杠杆与强平距离检查（近似强平距离 ≈ 90% / leverage）
    approx_liq_pct = (90.0 / leverage) if leverage > 1.0 else 100.0
    margin_1u = notional_1u / max(1.0, leverage)
    liq_warning = leverage > 1.0 and stop_pct >= approx_liq_pct * 0.75

    sign = 1.0 if direction == "long" else -1.0
    pyramid = []
    cum_qty = 0.0
    cum_cost = 0.0
    for u in range(1, max_units + 1):
        u_entry = entry_price + sign * (u - 1) * add_step_n * n_value
        u_stop = u_entry - sign * stop_n_mult * n_value
        cum_qty += raw_unit_qty
        cum_cost += raw_unit_qty * u_entry
        avg_price = cum_cost / cum_qty if cum_qty > 0 else u_entry
        # 经典 2N 止损会随最新加仓同步抬高所有仓位止损至 u_stop
        total_risk_if_stopped = abs(avg_price - u_stop) * cum_qty * dollars_per_point
        pyramid.append({
            "unit": u,
            "entry_price": round(u_entry, 4),
            "qty_added": round(raw_unit_qty, 4),
            "cum_qty": round(cum_qty, 4),
            "cum_notional": round(cum_qty * u_entry * dollars_per_point, 2),
            "cum_margin": round((cum_qty * u_entry * dollars_per_point) / max(1.0, leverage), 2),
            "unified_stop": round(u_stop, 4),
            "total_risk_usd": round(total_risk_if_stopped, 2),
            "total_risk_pct": round((total_risk_if_stopped / account_equity) * 100.0, 2) if account_equity > 0 else 0.0,
        })

    return {
        "account_equity": account_equity,
        "effective_equity": round(effective_equity, 2),
        "drawdown_reduction_steps": dd_steps,
        "n_value": round(n_value, 4),
        "n_pct": round((n_value / entry_price) * 100.0, 2) if entry_price > 0 else 0.0,
        "dollar_volatility": round(dollar_vol, 4),
        "unit_qty": round(raw_unit_qty, 4),
        "notional_1u": round(notional_1u, 2),
        "margin_1u": round(margin_1u, 2),
        "effective_leverage_1u": round(notional_1u / account_equity, 2) if account_equity > 0 else 0.0,
        "stop_price_1u": round(entry_price - sign * stop_dist, 4),
        "stop_dist_pct": round(stop_pct, 2),
        "risk_1u_usd": round(risk_per_unit_at_stop, 2),
        "approx_liq_pct": round(approx_liq_pct, 2),
        "liq_warning": liq_warning,
        "unit_limits": {
            "single_market": 4,
            "closely_correlated": 6,
            "loosely_correlated": 10,
            "single_direction": 12,
        },
        "pyramid_schedule": pyramid,
    }


def analyze_turtle_signals(bars: List[Dict[str, float]]) -> Dict[str, Any]:
    """在真实 OHLCV 序列上计算海龟 N 值、S1 (20/10)、S2 (55/20) 通道与近期突破信号"""
    n_series = calc_turtle_n_series(bars, 20)
    highs = [float(b["high"]) for b in bars]
    lows = [float(b["low"]) for b in bars]
    closes = [float(b["close"]) for b in bars]
    m = len(bars)

    def hh(idx, win):
        return max(highs[max(0, idx - win):idx]) if idx > 0 else highs[0]

    def ll(idx, win):
        return min(lows[max(0, idx - win):idx]) if idx > 0 else lows[0]

    signals = []
    for i in range(55, m):
        h20, l20 = hh(i, 20), ll(i, 20)
        h55, l55 = hh(i, 55), ll(i, 55)
        h10, l10 = hh(i, 10), ll(i, 10)
        nv = n_series[i] or 0.0
        if highs[i] > h55:
            signals.append({"date": bars[i]["date"], "sys": "S2(55日)", "dir": "多头突破", "price": closes[i], "level": round(h55, 2), "n": round(nv, 2)})
        elif lows[i] < l55:
            signals.append({"date": bars[i]["date"], "sys": "S2(55日)", "dir": "空头破位", "price": closes[i], "level": round(l55, 2), "n": round(nv, 2)})
        elif highs[i] > h20:
            signals.append({"date": bars[i]["date"], "sys": "S1(20日)", "dir": "多头突破", "price": closes[i], "level": round(h20, 2), "n": round(nv, 2)})
        elif lows[i] < l20:
            signals.append({"date": bars[i]["date"], "sys": "S1(20日)", "dir": "空头破位", "price": closes[i], "level": round(l20, 2), "n": round(nv, 2)})

    last_i = m - 1
    last_n = n_series[last_i] or 0.0
    last_c = closes[last_i]
    return {
        "date": bars[last_i]["date"],
        "close": last_c,
        "turtle_n": round(last_n, 4),
        "turtle_n_pct": round(last_n / last_c * 100.0, 2) if last_c > 0 else 0.0,
        "s1_long_break": round(max(highs[-20:]), 2),
        "s1_short_break": round(min(lows[-20:]), 2),
        "s1_long_exit": round(min(lows[-10:]), 2),
        "s1_short_exit": round(max(highs[-10:]), 2),
        "s2_long_break": round(max(highs[-55:]), 2) if m >= 55 else None,
        "s2_short_break": round(min(lows[-55:]), 2) if m >= 55 else None,
        "s2_long_exit": round(min(lows[-20:]), 2),
        "s2_short_exit": round(max(highs[-20:]), 2),
        "recent_signals": signals[-12:],
    }


def calc_edge_ratio(bars: List[Dict[str, float]], entry_indices: List[int], directions: List[int], horizon: int = 20) -> Dict[str, float]:
    """海龟第 5 章优势比率 E-Ratio = avg(MFE/N) / avg(MAE/N)"""
    n_series = calc_turtle_n_series(bars, 20)
    mfe_n_list, mae_n_list = [], []
    for idx, d in zip(entry_indices, directions):
        if idx >= len(bars) - 1 or n_series[idx] is None or n_series[idx] <= 0:
            continue
        entry = float(bars[idx]["close"])
        nv = n_series[idx]
        end = min(len(bars), idx + 1 + horizon)
        seg = bars[idx + 1:end]
        if not seg:
            continue
        if d > 0:
            mfe = max(0.0, max(float(b["high"]) for b in seg) - entry)
            mae = max(0.0, entry - min(float(b["low"]) for b in seg))
        else:
            mfe = max(0.0, entry - min(float(b["low"]) for b in seg))
            mae = max(0.0, max(float(b["high"]) for b in seg) - entry)
        mfe_n_list.append(mfe / nv)
        mae_n_list.append(mae / nv)
    if not mfe_n_list or sum(mae_n_list) == 0:
        return {"count": 0, "avg_mfe_n": 0.0, "avg_mae_n": 0.0, "e_ratio": 0.0}
    avg_mfe = sum(mfe_n_list) / len(mfe_n_list)
    avg_mae = sum(mae_n_list) / len(mae_n_list)
    return {
        "count": len(mfe_n_list),
        "avg_mfe_n": round(avg_mfe, 3),
        "avg_mae_n": round(avg_mae, 3),
        "e_ratio": round(avg_mfe / avg_mae, 3),
    }

"""
《期权投资策略（第4版）》（麦克米伦）Python 量化期权分析引擎
与 volume_price_indicators.py 配套使用，实现：
1. 股票历史波动率（HV10 / HV20 / HV60 / HV100 与波动率百分位 — 第六部分核心）
2. Black-Scholes 欧式期权定价与五大希腊字母（Delta, Gamma, Theta, Vega, Rho — 第28/40章）
3. 隐含波动率（IV）牛顿迭代反推与 HV/IV 剪刀差判定
4. 相等头寸（ESP）与经典多腿期权策略盈亏测算（Covered Call / Collar / Vertical Spread / Straddle / Strangle / Butterfly / Iron Condor）
5. 基于股票量价状态的自动期权策略匹配建议

用法示例:
    python options_analytics.py aapl_sample.csv
"""

from __future__ import annotations
import math
import sys
import json
import numpy as np
import pandas as pd
from volume_price_indicators import load_ohlcv_csv, run_full_pipeline


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def bs_price_and_greeks(
    S: float,
    K: float,
    T_years: float,
    r: float,
    sigma: float,
    option_type: str = "call",
    q: float = 0.0,
) -> dict[str, float]:
    """Black-Scholes-Merton 定价与五大希腊字母（Theta 按单日日历衰减、Vega/Rho 按 1% 变动计）。"""
    opt = option_type.lower()
    if T_years <= 1e-8 or sigma <= 1e-8:
        intrinsic = max(0.0, S - K) if opt == "call" else max(0.0, K - S)
        delta = (1.0 if S > K else 0.0) if opt == "call" else (-1.0 if S < K else 0.0)
        return {"price": round(intrinsic, 4), "delta": delta, "gamma": 0.0, "theta_day": 0.0, "vega_1pct": 0.0, "rho_1pct": 0.0}

    sqrt_t = math.sqrt(T_years)
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma * sigma) * T_years) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    disc_q = math.exp(-q * T_years)
    disc_r = math.exp(-r * T_years)
    pdf_d1 = _norm_pdf(d1)

    if opt == "call":
        price = S * disc_q * _norm_cdf(d1) - K * disc_r * _norm_cdf(d2)
        delta = disc_q * _norm_cdf(d1)
        theta_annual = (
            -(S * disc_q * pdf_d1 * sigma) / (2.0 * sqrt_t)
            - r * K * disc_r * _norm_cdf(d2)
            + q * S * disc_q * _norm_cdf(d1)
        )
        rho_annual = K * T_years * disc_r * _norm_cdf(d2)
    else:
        price = K * disc_r * _norm_cdf(-d2) - S * disc_q * _norm_cdf(-d1)
        delta = disc_q * (_norm_cdf(d1) - 1.0)
        theta_annual = (
            -(S * disc_q * pdf_d1 * sigma) / (2.0 * sqrt_t)
            + r * K * disc_r * _norm_cdf(-d2)
            - q * S * disc_q * _norm_cdf(-d1)
        )
        rho_annual = -K * T_years * disc_r * _norm_cdf(-d2)

    gamma = (disc_q * pdf_d1) / (S * sigma * sqrt_t)
    vega_annual = S * disc_q * pdf_d1 * sqrt_t

    return {
        "price": round(price, 4),
        "delta": round(delta, 4),
        "gamma": round(gamma, 5),
        "theta_day": round(theta_annual / 365.0, 4),
        "vega_1pct": round(vega_annual / 100.0, 4),
        "rho_1pct": round(rho_annual / 100.0, 4),
    }


def implied_volatility(
    market_price: float,
    S: float,
    K: float,
    T_years: float,
    r: float,
    option_type: str = "call",
    q: float = 0.0,
) -> float | None:
    """牛顿迭代反推隐含波动率 IV（第28/36章）。"""
    sigma = 0.30
    for _ in range(60):
        res = bs_price_and_greeks(S, K, T_years, r, sigma, option_type, q)
        diff = res["price"] - market_price
        if abs(diff) < 1e-5:
            return round(sigma, 4)
        vega = res["vega_1pct"] * 100.0
        if abs(vega) < 1e-7:
            break
        sigma = max(0.01, min(5.0, sigma - diff / vega))
    return None


def compute_historical_volatility(df: pd.DataFrame) -> dict[str, float | None]:
    """麦克米伦第六部分（第36/39章）：基于对数收益率的多周期历史波动率 HV10/20/60/100 及当前 HV20 分位。"""
    log_ret = np.log(df["close"] / df["close"].shift(1))
    out: dict[str, float | None] = {}
    for w in [10, 20, 60, 100]:
        hv_series = log_ret.rolling(w).std() * math.sqrt(252)
        val = hv_series.iloc[-1]
        out[f"HV{w}"] = round(float(val), 4) if pd.notna(val) else None
    hv20 = (log_ret.rolling(20).std() * math.sqrt(252)).dropna()
    if len(hv20) > 10:
        cur = hv20.iloc[-1]
        pct_rank = float((hv20 <= cur).mean())
        out["HV20_percentile_1y"] = round(pct_rank, 4)
        out["HV20_min_1y"] = round(float(hv20.min()), 4)
        out["HV20_max_1y"] = round(float(hv20.max()), 4)
    return out


def recommend_options_playbook(vp_summary: dict, hv_info: dict) -> list[dict]:
    """融合《量价关系操作要诀》状态 + 《期权投资策略》波动率结构，输出匹配策略清单。"""
    regime = vp_summary.get("ma_regime", "")
    hv_pct = hv_info.get("HV20_percentile_1y")
    low_vol = hv_pct is not None and hv_pct < 0.30
    high_vol = hv_pct is not None and hv_pct > 0.70

    recs = []
    if "多头" in regime or "偏多" in regime:
        recs.append({
            "strategy": "持保看涨立权（Covered Call） / 领圈套利（Collar）",
            "fit_reason": "标的处于均线多头助涨区；若已临近 52 周高档压力位，可卖出虚值看涨期权收租降本或加买虚值看跌期权锁利。",
            "book_ref": "第2章 持保看涨立权 · 第23章 领圈套利",
        })
        recs.append({
            "strategy": "牛市看涨价差（Bull Call Spread） / LEAPS 替代持股",
            "fit_reason": "顺应 21MA/65MA 多头方向，同时用价差降低权利金成本与 Vega/Theta 损耗。",
            "book_ref": "第7章 牛市套利 · 第25章 长期期权 LEAPS",
        })
    elif "空头" in regime or "偏空" in regime:
        recs.append({
            "strategy": "保护性看跌期权（Protective Put） / 熊市看跌价差（Bear Put Spread）",
            "fit_reason": "标的跌破 21MA/65MA 处于空头反压阶段，持股者可用保护性看跌锁定下行底线，看空者用垂直价差控成本。",
            "book_ref": "第17章 拥有股票同时买进看跌 · 第22章 基本看跌套利",
        })
        recs.append({
            "strategy": "现金担保卖出虚值看跌（Cash-Secured Put，仅限关键黄金分割支撑位）",
            "fit_reason": "若愿在下方 0.382/0.500/0.618 支撑位低吸建仓且隐含波动率偏高，可用卖跌收取高额时间价值（严禁超额杠杆）。",
            "book_ref": "第19章 出售看跌期权",
        })

    if low_vol:
        recs.append({
            "strategy": "波动率买方（买跨式 Long Straddle / 日历套利 Calendar Spread / 反向套利）",
            "fit_reason": f"当前 20 日历史波动率处于近一年低位（分位 {hv_pct*100:.1f}%），符合麦克米伦「低波动买波动率」高胜率环境。",
            "book_ref": "第18章 买进跨式 · 第36/39章 波动率交易",
        })
    elif high_vol:
        recs.append({
            "strategy": "波动率卖方 / 限损收租（铁鹰 Iron Condor / 蝶式 Butterfly / 信用价差）",
            "fit_reason": f"当前 20 日历史波动率处于近一年高位（分位 {hv_pct*100:.1f}%），均值回归概率高，优先选用双边限损卖方策略。",
            "book_ref": "第10章 蝶式套利 · 第20/37章 波动率影响",
        })
    return recs


if __name__ == "__main__":
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "aapl_sample.csv"
    df_in = load_ohlcv_csv(csv_path)
    _, _, vp = run_full_pipeline(df_in)
    hv = compute_historical_volatility(df_in)
    spot = vp["close"]
    atm_k = round(spot / 5.0) * 5.0
    sigma = hv.get("HV20") or 0.28
    report = {
        "csv": csv_path,
        "spot": spot,
        "ma_regime": vp["ma_regime"],
        "historical_volatility": hv,
        "atm_30d_call_bs": bs_price_and_greeks(spot, atm_k, 30 / 365.0, 0.045, sigma, "call"),
        "atm_30d_put_bs": bs_price_and_greeks(spot, atm_k, 30 / 365.0, 0.045, sigma, "put"),
        "recommended_strategies": recommend_options_playbook(vp, hv),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))

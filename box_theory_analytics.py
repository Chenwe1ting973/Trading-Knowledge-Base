"""
《股价波动原理与箱体理论》（黄韦中）股票量化分析与箱体检测引擎
支持任意包含 Date/Open/High/Low/Close/Volume（中英文列名均可）的日线 CSV，
完整还原原书核心量化模型：
  1. 自动股票箱体识别与五大停损停利防守位（第三章：箱幅放大续抱、前箱顶 C 点、最后上升箱底 D 点）
  2. 箱体两大测幅系统（N型 H+L-L0、攻击堆箱法 BoxTop+k*H、调整叠箱法 PullbackLow+H 及多工具共振检测）
  3. 哈兹法则 10% 惯性买卖通道（第二章 A-M.013：HH/SH=HH*0.90、LL/BL=LL*1.10）
  4. 制式取箱法：低上倍数取箱（第三章 A-M.017：一开~十开）与整数关卡取箱
  5. 第四章 K 线出场体检（攻击棒线防守低点、满足区隔笔不日出收黑、10MA 趋势控盘）
  6. 第四章风险报酬比校验（RR = 预期报酬 / 单笔风险，原书标准 RR >= 200%）

用法示例:
    python box_theory_analytics.py aapl_sample.csv
"""

from __future__ import annotations
import sys
import json
from typing import Any
import numpy as np
import pandas as pd

from volume_price_indicators import load_ohlcv_csv


# =============================================================================
# 1. 箱体测幅两大系统：N型测幅 + 跳箱原理（堆箱/叠箱）+ 制式取箱
# =============================================================================

def box_target_projections(
    l0: float,
    box_bottom: float,
    box_top: float,
    pullback_low: float | None = None,
    direction: str = "long",
) -> dict[str, Any]:
    """
    原书第三章（p.118–121）：箱体目标计算两大系统与多工具交叉共振比对。
    - N型测幅：目标 = BoxTop + BoxBottom - L0（多头 L0 为起涨点，空头 l0 传起跌高点 H0）
    - 堆箱法（攻击走势，无重叠）：BoxTop + k * H（空头对称 BoxBottom - k * H）
    - 叠箱法（调整走势，有重叠）：pullback_low + H（空头对称 rebound_high - H）
    """
    if box_top <= box_bottom:
        raise ValueError("box_top 必须大于 box_bottom")
    h = box_top - box_bottom
    n_target = box_top + box_bottom - l0

    if direction == "long":
        stack = {
            "1倍堆箱（攻击基本目标）": round(box_top + h, 4),
            "2倍堆箱（强势延伸目标）": round(box_top + 2 * h, 4),
            "3倍堆箱（主升极值目标）": round(box_top + 3 * h, 4),
        }
        pb = pullback_low if pullback_low is not None else (box_bottom + 0.35 * h)
        overlap = {
            "1倍叠箱（调整走势目标）": round(pb + h, 4),
            "箱中轴叠箱参考": round((box_top + box_bottom) / 2 + h, 4),
        }
    else:
        stack = {
            "1倍向下堆箱（空头基本目标）": round(box_bottom - h, 4),
            "2倍向下堆箱（空头延伸目标）": round(box_bottom - 2 * h, 4),
            "3倍向下堆箱（空头极值目标）": round(box_bottom - 3 * h, 4),
        }
        pb = pullback_low if pullback_low is not None else (box_top - 0.35 * h)
        overlap = {
            "1倍向下叠箱（调整反弹后目标）": round(pb - h, 4),
            "箱中轴向下叠箱参考": round((box_top + box_bottom) / 2 - h, 4),
        }

    resonances = []
    for label, val in list(stack.items()) + list(overlap.items()):
        if abs(val) > 1e-6 and abs(n_target - val) / abs(val) <= 0.05:
            resonances.append(f"N型目标({n_target:.2f}) 与 {label}({val:.2f}) 相差<=5%，形成高胜率共振满足区")

    return {
        "direction": direction,
        "box_height": round(h, 4),
        "n_type_target": round(n_target, 4),
        "stack_targets": stack,
        "overlap_targets": overlap,
        "resonances": resonances,
    }


def low_multiple_box_levels(df: pd.DataFrame, n: int = 54, p: int = 1) -> dict[str, Any]:
    """原书第三章 A-M.017 低上倍数取箱法：LL = LLV(Low, N), k开 = LL * (1 + k * P / 10)。"""
    sub = df.tail(min(len(df), n))
    ll = float(sub["low"].min())
    close = float(df["close"].iloc[-1])
    step_pct = p / 10.0
    levels = {f"{k}开 (+{k * p * 10}%)": round(ll * (1 + k * step_pct), 4) for k in range(1, 11)}
    cur_k = int(max(0, np.floor(((close / ll) - 1.0) / step_pct))) if ll > 0 else 0
    next_lvl = round(ll * (1 + (cur_k + 1) * step_pct), 4)
    return {
        "N": n,
        "P": p,
        "LL": round(ll, 4),
        "current_close": round(close, 4),
        "current_step": f"{cur_k}开 (+{cur_k * p * 10}%)",
        "next_level": next_lvl,
        "levels": levels,
    }


def integer_grid_boxes(center: float, step: float = 5.0) -> dict[str, float]:
    """原书第三章整数关卡取箱法（以中轴 N 与步长 P 划出上下各五层水平线）。"""
    out = {"中轴": round(center, 4)}
    for k in range(1, 6):
        out[f"上{k}层"] = round(center + k * step, 4)
        out[f"下{k}层"] = round(center - k * step, 4)
    return out


# =============================================================================
# 2. 哈兹法则 10% 惯性买卖通道（第二章 A-M.013）
# =============================================================================

def hatz_rule_signals(df: pd.DataFrame, n: int = 12) -> dict[str, Any]:
    """原书第二章哈兹法则：HH = HHV(H,N), SH = HH*0.90; LL = LLV(L,N), BL = LL*1.10。"""
    sub = df.tail(min(len(df), n))
    hh = float(sub["high"].max())
    ll = float(sub["low"].min())
    sh = hh * 0.90
    bl = ll * 1.10
    close = float(df["close"].iloc[-1])
    if close <= sh:
        status = "跌破 SH（高点回落>=10%，空头惯性警戒）"
    elif close >= bl:
        status = "站上 BL（低点反弹>=10%，多头惯性偏强）"
    else:
        status = "位于 10% 惯性通道内部震荡"
    return {
        "N": n,
        "HH": round(hh, 4),
        "SH_sell_ref": round(sh, 4),
        "LL": round(ll, 4),
        "BL_buy_ref": round(bl, 4),
        "close": round(close, 4),
        "status": status,
    }


# =============================================================================
# 3. 自动股票箱体识别 + 五大停损停利位 + 第四章 K 线出场与风险报酬比
# =============================================================================

def detect_swing_boxes(df: pd.DataFrame, min_bars: int = 8, lookback: int = 140) -> list[dict[str, Any]]:
    """沿近期 K 线按箱体整理与有效突破/跌破自动切分连续股票箱。"""
    sub = df.tail(min(len(df), lookback)).reset_index(drop=True)
    if len(sub) < min_bars:
        return []
    boxes = []
    cur_start = 0
    b_top = float(sub.loc[0, "high"])
    b_bot = float(sub.loc[0, "low"])

    for i in range(1, len(sub)):
        bar = sub.loc[i]
        length = i - cur_start
        if length >= min_bars and (bar["close"] > b_top * 1.003 or bar["close"] < b_bot * 0.997):
            b_dir = "up" if bar["close"] > b_top * 1.003 else "down"
            boxes.append({
                "start_date": str(sub.loc[cur_start, "date"])[:10],
                "end_date": str(sub.loc[i - 1, "date"])[:10],
                "box_bottom": round(b_bot, 4),
                "box_top": round(b_top, 4),
                "box_height": round(b_top - b_bot, 4),
                "bars": int(length),
                "break_dir": b_dir,
                "break_date": str(bar["date"])[:10],
            })
            cur_start = i
            b_top = float(bar["high"])
            b_bot = float(bar["low"])
        else:
            b_top = max(b_top, float(bar["high"]))
            b_bot = min(b_bot, float(bar["low"]))

    boxes.append({
        "start_date": str(sub.loc[cur_start, "date"])[:10],
        "end_date": str(sub.loc[len(sub) - 1, "date"])[:10],
        "box_bottom": round(b_bot, 4),
        "box_top": round(b_top, 4),
        "box_height": round(b_top - b_bot, 4),
        "bars": int(len(sub) - cur_start),
        "break_dir": "active",
        "break_date": None,
    })
    return boxes


def detect_kline_exit_signals(df: pd.DataFrame) -> dict[str, Any]:
    """原书第四章：10MA 趋势控盘、近期攻击棒线防守低点、高档隔笔不日出收黑检测。"""
    out = df.copy()
    out["MA10"] = out["close"].rolling(10).mean()
    out["MV5"] = out["volume"].rolling(5).mean()
    last = out.iloc[-1]
    prev = out.iloc[-2] if len(out) >= 2 else last

    last_atk = None
    for i in range(len(out) - 1, max(0, len(out) - 26), -1):
        row = out.iloc[i]
        body_pct = (row["close"] - row["open"]) / max(row["open"], 1e-6)
        mv5 = row["MV5"]
        if body_pct >= 0.02 and (pd.isna(mv5) or row["volume"] >= mv5):
            last_atk = {
                "date": str(row["date"])[:10],
                "attack_low_stop": round(float(row["low"]), 4),
                "attack_high": round(float(row["high"]), 4),
                "still_holding": bool(last["close"] >= row["low"]),
            }
            break

    no_sunrise_black = bool(
        prev["close"] > prev["open"]
        and last["high"] <= prev["high"]
        and last["close"] < last["open"]
    )
    ma10 = None if pd.isna(last["MA10"]) else round(float(last["MA10"]), 4)
    below_ma10 = bool(ma10 is not None and last["close"] < ma10)

    return {
        "MA10": ma10,
        "below_MA10": below_ma10,
        "no_sunrise_black_trigger": no_sunrise_black,
        "last_attack_bar": last_atk,
    }


def risk_reward_audit(
    entry: float,
    stop_loss: float,
    target: float,
    direction: str = "long",
    account_equity: float | None = None,
    max_risk_pct: float = 0.02,
) -> dict[str, Any]:
    """原书第四章风险评估：风险报酬比 RR = (目标-进场)/(进场-停损)，基准门槛 >= 200%。"""
    risk = (entry - stop_loss) if direction == "long" else (stop_loss - entry)
    reward = (target - entry) if direction == "long" else (entry - target)
    if risk <= 0:
        return {"valid": False, "reason": "停损价方向错误（风险 <= 0）"}
    rr_ratio = reward / risk
    rr_pct = rr_ratio * 100.0
    if rr_pct >= 200.0:
        verdict = "达标（RR >= 200%，符合原书低风险高报酬进场标准）"
    elif rr_pct >= 100.0:
        verdict = "偏低（100% <= RR < 200%，宜等待回测拉高盈亏比或轻仓）"
    else:
        verdict = "不达标（RR < 100%，风险大于报酬，原书禁止开仓）"

    res: dict[str, Any] = {
        "valid": True,
        "direction": direction,
        "entry": round(entry, 4),
        "stop_loss": round(stop_loss, 4),
        "target": round(target, 4),
        "risk_per_share": round(risk, 4),
        "risk_pct_of_entry": round((risk / entry) * 100.0, 2),
        "reward_per_share": round(reward, 4),
        "rr_ratio": round(rr_ratio, 2),
        "rr_pct": round(rr_pct, 1),
        "passes_200pct_rule": bool(rr_pct >= 200.0),
        "verdict": verdict,
    }
    if account_equity is not None and account_equity > 0:
        max_loss_amt = account_equity * max_risk_pct
        res["suggested_max_shares"] = int(max_loss_amt // risk)
    return res


def run_box_diagnosis(df: pd.DataFrame) -> dict[str, Any]:
    """一键运行完整箱体理论 + 哈兹法则 + 低上倍数 + K线出场综合诊断。"""
    boxes = detect_swing_boxes(df)
    active = boxes[-1]
    prev_box = boxes[-2] if len(boxes) >= 2 else None
    up_boxes = [b for b in boxes if b["break_dir"] == "up"]
    last_up = up_boxes[-1] if up_boxes else prev_box

    last_close = float(df["close"].iloc[-1])
    last_date = str(df["date"].iloc[-1])[:10]
    h = active["box_height"]
    pos_pct = (last_close - active["box_bottom"]) / h if h > 1e-6 else 0.5

    if prev_box and prev_box["break_dir"] == "up" and active["bars"] <= 8 and last_close >= prev_box["box_top"] * 0.985:
        state = "突破前箱顶·关后洗盘/续攻"
    elif prev_box and prev_box["break_dir"] == "up" and last_close < prev_box["box_top"]:
        state = "跌破前一箱顶（C点转弱警戒）"
    elif prev_box and prev_box["break_dir"] == "down":
        state = "跌破前箱底·空头压力带压制"
    elif pos_pct >= 0.85:
        state = "逼近箱顶压力（观察带量突破或滞涨）"
    elif pos_pct <= 0.18:
        state = "逼近箱底支撑（观察缩量止跌）"
    else:
        state = "箱体内震荡观望"

    l0 = float(df.tail(min(len(df), 80))["low"].min())
    proj = box_target_projections(
        l0=l0,
        box_bottom=active["box_bottom"],
        box_top=active["box_top"],
        pullback_low=active["box_bottom"] + 0.35 * h,
        direction="long",
    )
    trail_c = prev_box["box_top"] if prev_box else active["box_top"]
    final_d = last_up["box_bottom"] if last_up else active["box_bottom"]
    rr = risk_reward_audit(
        entry=last_close,
        stop_loss=min(last_close * 0.96, active["box_bottom"]),
        target=proj["stack_targets"]["1倍堆箱（攻击基本目标）"],
        direction="long",
    )

    return {
        "summary": {
            "date": last_date,
            "close": round(last_close, 4),
            "box_state": state,
            "active_box": active,
            "prev_box": prev_box,
            "position_in_box_pct": round(pos_pct * 100.0, 1),
            "trail_stop_C_prev_top": round(trail_c, 4),
            "final_stop_D_last_up_bottom": round(final_d, 4),
        },
        "projections": proj,
        "hatz_12": hatz_rule_signals(df, 12),
        "hatz_34": hatz_rule_signals(df, 34),
        "low_multiple_54": low_multiple_box_levels(df, 54, 1),
        "kline_exits": detect_kline_exit_signals(df),
        "risk_reward_sample": rr,
        "all_boxes_count": len(boxes),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python box_theory_analytics.py <ohlcv.csv>")
        sys.exit(1)
    df_in = load_ohlcv_csv(sys.argv[1])
    report = run_box_diagnosis(df_in)
    print(json.dumps(report, ensure_ascii=False, indent=2))

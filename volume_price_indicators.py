"""
《量价关系操作要诀》（黄韦中）股票投研量化指标计算库
支持任意包含 Date/Open/High/Low/Close/Volume（中英文列名均可）的股票日线 CSV。

用法示例:
    python volume_price_indicators.py aapl_sample.csv
"""

from __future__ import annotations
import sys
import json
import numpy as np
import pandas as pd


# =============================================================================
# 1. 空间测量工具（第一章：测量的概念）
# =============================================================================

def golden_spiral_targets(p: float, q: float, direction: str = "long") -> dict[str, float]:
    """黄金螺旋目标测量：由初升/初跌段 (P -> Q) 测算各级满足点。"""
    span = abs(q - p)
    ratios = [
        ("1.618x（弱势/起码目标）", 1.618),
        ("2.000x（标准一倍/等幅）", 2.000),
        ("2.618x（正常主升目标）", 2.618),
        ("3.236x（正常强势目标）", 3.236),
        ("4.236x（强势攻击目标）", 4.236),
        ("5.236x（强势延伸目标）", 5.236),
        ("6.854x（超强势极值目标）", 6.854),
    ]
    if direction == "long":
        return {label: round(p + span * k, 4) for label, k in ratios}
    return {label: round(p - span * k, 4) for label, k in ratios}


def lever_targets(p: float, q: float, r: float, direction: str = "long") -> dict[str, float]:
    """杠杆原理（N型测量）：由 P->Q->R 测算缩小浪/等浪/扩大浪目标。"""
    span = abs(q - p)
    ratios = [("0.618x（缩小浪）", 0.618), ("1.000x（等浪）", 1.0), ("1.618x（扩大浪）", 1.618)]
    if direction == "long":
        return {label: round(r + span * k, 4) for label, k in ratios}
    return {label: round(r - span * k, 4) for label, k in ratios}


def golden_retracement(p: float, q: float, direction: str = "long") -> dict[str, float]:
    """黄金比例空间分割：测算多头回档支撑 / 空头反弹压力。"""
    span = abs(q - p)
    ratios = [
        ("0.236（超弱势回档/反弹）", 0.236),
        ("0.382（弱势回档/反弹）", 0.382),
        ("0.500（正常二分之一位）", 0.500),
        ("0.618（强势黄金分割位）", 0.618),
        ("0.764（超强势深幅位）", 0.764),
    ]
    if direction == "long":
        return {label: round(q - span * k, 4) for label, k in ratios}
    return {label: round(q + span * k, 4) for label, k in ratios}


# =============================================================================
# 2. 标准化读取与核心量价指标流水线
# =============================================================================

COL_ALIASES = {
    "date": ["date", "datetime", "time", "日期", "交易日期", "时间"],
    "open": ["open", "开盘", "开盘价"],
    "high": ["high", "最高", "最高价"],
    "low": ["low", "最低", "最低价"],
    "close": ["close", "adj close", "收盘", "收盘价"],
    "volume": ["volume", "vol", "成交量", "量"],
}


def load_ohlcv_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    rename_map = {}
    lower_cols = {c.strip().lower(): c for c in df.columns}
    for std, aliases in COL_ALIASES.items():
        for a in aliases:
            if a in lower_cols:
                rename_map[lower_cols[a]] = std
                break
    df = df.rename(columns=rename_map)
    required = ["date", "open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"CSV 缺少必要字段: {missing}，当前列: {list(df.columns)}")
    df = df[required].copy()
    df["date"] = pd.to_datetime(df["date"])
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = pd.to_numeric(
            df[c].astype(str).str.replace("$", "", regex=False).str.replace(",", "", regex=False),
            errors="coerce",
        )
    df = df.dropna().sort_values("date").reset_index(drop=True)
    return df


def classify_volume_level(ratio: float) -> str:
    """原书第一章：单日量比八级量能精确分类（R = V_t / V_{t-1}）。"""
    if pd.isna(ratio):
        return "无基准"
    if ratio > 2.0:
        return "量暴增 (>2.0x)"
    if ratio > 1.6:
        return "量急增-攻击量 (1.6~2.0x)"
    if ratio > 1.3:
        return "量增 (1.3~1.6x)"
    if ratio > 1.0:
        return "量微增 (1.0~1.3x)"
    if ratio > 0.7:
        return "量微缩 (0.7~1.0x)"
    if ratio > 0.5:
        return "量缩 (0.5~0.7x)"
    if ratio > 0.25:
        return "量急缩 (0.25~0.5x)"
    return "量窒息 (<=0.25x)"


def add_ma_system(df: pd.DataFrame) -> pd.DataFrame:
    """第一章：均线助涨助跌体系（日线 10/21/65/130/260MA + 乖离率 + 次日扣抵价）。"""
    out = df.copy()
    for n in [10, 21, 65, 130, 260]:
        out[f"MA{n}"] = out["close"].rolling(n).mean()
        out[f"MA{n}_slope"] = out[f"MA{n}"].diff()
        out[f"MA{n}_bias"] = (out["close"] - out[f"MA{n}"]) / out[f"MA{n}"]
        # 次日扣抵价：第 t+1 日计算 N 日均线时将被踢出的收盘价即 Close[t - N + 1]
        out[f"MA{n}_next_deduct"] = out["close"].shift(n - 1)

    def _ma_regime(row):
        if pd.isna(row["MA65"]):
            return "数据不足"
        if row["close"] > row["MA21"] > row["MA65"] and row["MA21_slope"] > 0 and row["MA65_slope"] > 0:
            return "标准多头排列（均线助涨）"
        if row["close"] < row["MA21"] < row["MA65"] and row["MA21_slope"] < 0 and row["MA65_slope"] < 0:
            return "标准空头排列（均线助跌）"
        if row["close"] > row["MA65"] and row["MA65_slope"] > 0:
            return "中期偏多（65MA助涨保护）"
        if row["close"] < row["MA65"] and row["MA65_slope"] < 0:
            return "中期偏空（65MA反压）"
        return "均线纠结/转折观察期"

    out["ma_regime"] = out.apply(_ma_regime, axis=1)
    return out


def add_volume_system(df: pd.DataFrame) -> pd.DataFrame:
    """第一章：单日八级量能 + 日线 5MV/21MV 量潮六大状态。"""
    out = df.copy()
    out["vol_ratio"] = out["volume"] / out["volume"].shift(1)
    out["vol_level"] = out["vol_ratio"].apply(classify_volume_level)
    out["MV5"] = out["volume"].rolling(5).mean()
    out["MV21"] = out["volume"].rolling(21).mean()
    out["MV5_slope"] = out["MV5"].diff()
    out["MV21_slope"] = out["MV21"].diff()

    def _vol_tide(i):
        if i < 21 or pd.isna(out.loc[i, "MV21"]):
            return "数据不足"
        mv5, mv21 = out.loc[i, "MV5"], out.loc[i, "MV21"]
        pmv5, pmv21 = out.loc[i - 1, "MV5"], out.loc[i - 1, "MV21"]
        dmv5, dmv21 = out.loc[i, "MV5_slope"], out.loc[i, "MV21_slope"]
        if mv5 > mv21 and pmv5 <= pmv21:
            return "量潮空转多（5MV金叉21MV）"
        if mv5 < mv21 and pmv5 >= pmv21:
            return "量潮多转空（5MV死叉21MV）"
        if mv5 > mv21:
            return "量潮多头·趋势量增盘" if dmv5 >= 0 else "量潮多头·趋势量缩盘（洗盘/作价观察）"
        return "量潮空头·趋势量增盘（试单/诱多观察）" if dmv5 >= 0 else "量潮空头·趋势量缩盘"

    out["vol_tide"] = [_vol_tide(i) for i in range(len(out))]
    return out


def add_pattern_signals(df: pd.DataFrame) -> pd.DataFrame:
    """第二/三/四章：单日 K 线结构、三日量价形态与主力出货/洗盘信号自动扫描。"""
    out = df.copy()
    body = (out["close"] - out["open"]).abs()
    upper_shadow = out["high"] - np.maximum(out["open"], out["close"])
    rng = (out["high"] - out["low"]).replace(0, np.nan)
    pct = out["close"].pct_change()

    out["ret_pct"] = pct
    out["is_yang"] = out["close"] > out["open"]
    out["is_sunrise"] = (out["high"] > out["high"].shift(1)) & (out["low"] >= out["low"].shift(1))
    out["is_sunset"] = (out["high"] < out["high"].shift(1)) & (out["low"] < out["low"].shift(1))
    out["is_inside"] = (out["high"] <= out["high"].shift(1)) & (out["low"] >= out["low"].shift(1))
    out["roll20_high"] = out["high"].rolling(20).max()
    out["roll20_low"] = out["low"].rolling(20).min()

    signals = []
    for i in range(len(out)):
        tags = []
        if i < 21:
            signals.append("")
            continue
        c, o, h, l, v = out.loc[i, ["close", "open", "high", "low", "volume"]]
        c1, o1, h1, l1, v1 = out.loc[i - 1, ["close", "open", "high", "low", "volume"]]
        c2, o2, h2, l2, v2 = out.loc[i - 2, ["close", "open", "high", "low", "volume"]]
        ma21 = out.loc[i, "MA21"]
        mv21 = out.loc[i, "MV21"]
        above_ma21 = pd.notna(ma21) and (c >= ma21)

        # 类避雷针（高档长上影警戒）
        if h >= out.loc[i, "roll20_high"] * 0.995 and upper_shadow.iloc[i] >= max(body.iloc[i] * 1.5, rng.iloc[i] * 0.45):
            tags.append("警戒:高档类避雷针")

        # 三日量增再量增 (V2 < V1 < V)
        if v2 < v1 < v and above_ma21:
            if c2 > o2 and c1 > o1 and c > o and o1 >= c2 * 0.998 and o >= c1 * 0.998:
                tags.append("看多:三日量增三阳强攻")
            elif c2 > o2 and c1 > o1 and c < o and out.loc[i, "is_sunrise"]:
                tags.append("警戒:三日量增第三日日出收阴")
            elif out.loc[i - 1, "is_inside"] and c2 > o2 and c > h2:
                tags.append("看多:量增型内困三日翻红")

        # 三日量缩再量缩 (V2 > V1 > V)
        if v2 > v1 > v and above_ma21:
            if c > c1 > c2 and l >= l1:
                tags.append("洗盘/看多:三日量缩惜售垫高")
            elif out.loc[i, "is_inside"] and l >= l1:
                tags.append("洗盘:三日量缩收敛低点垫高")

        # 量缩后再量增过前量 (V1 < V2 and V > V2)
        if v1 < v2 and v > v2 and above_ma21:
            if out.loc[i - 1, "is_inside"] and c > o and c > h2:
                tags.append("看多:缩量后放量内困三日翻红")

        # 量增后再量缩 (V2 < V1 and V < V1)
        if v2 < v1 and v < v1 and above_ma21:
            if c1 < o1 and c > o and c > h1:
                tags.append("洗盘:量增后量缩一日换手再攻")
            elif out.loc[i, "is_sunset"] and c < o and (o - c) / max(c1, 1e-6) > 0.015:
                tags.append("警戒:放量滞涨接缩量长阴日落")

        # 高档暴量收阴出货警戒
        if pd.notna(out.loc[i, "vol_ratio"]) and out.loc[i, "vol_ratio"] > 2.0 and h >= out.loc[i, "roll20_high"] * 0.99 and c < o:
            tags.append("警戒:创高暴量收阴出货疑虑")

        # 均线回测缩量洗盘观察
        if pd.notna(ma21) and out.loc[i, "MA21_slope"] > 0:
            near_ma21 = (l <= ma21 * 1.015) and (c >= ma21 * 0.995)
            if near_ma21 and v < mv21 * 0.85:
                tags.append("洗盘:21MA缩量回测防守")

        signals.append(" | ".join(tags))

    out["vp_signals"] = signals
    return out


def compute_weekly_wave(df: pd.DataFrame) -> pd.DataFrame:
    """第二章：周线波浪均线（6/26/52MA）与核心波浪均量（6MV/26MV）。"""
    w = (
        df.set_index("date")
        .resample("W-FRI")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna()
        .reset_index()
    )
    w["W_MA6"] = w["close"].rolling(6).mean()
    w["W_MA26"] = w["close"].rolling(26).mean()
    w["W_MA52"] = w["close"].rolling(52).mean()
    w["W_MV6"] = w["volume"].rolling(6).mean()
    w["W_MV26"] = w["volume"].rolling(26).mean()

    cross = []
    for i in range(len(w)):
        if i == 0 or pd.isna(w.loc[i, "W_MV26"]) or pd.isna(w.loc[i - 1, "W_MV26"]):
            cross.append("")
            continue
        if w.loc[i, "W_MV6"] > w.loc[i, "W_MV26"] and w.loc[i - 1, "W_MV6"] <= w.loc[i - 1, "W_MV26"]:
            cross.append("周线6MV金叉26MV（波段起浪）")
        elif w.loc[i, "W_MV6"] < w.loc[i, "W_MV26"] and w.loc[i - 1, "W_MV6"] >= w.loc[i - 1, "W_MV26"]:
            cross.append("周线6MV死叉26MV（退潮/疑虑）")
        else:
            cross.append("周量多头(MV6>MV26)" if w.loc[i, "W_MV6"] > w.loc[i, "W_MV26"] else "周量空头(MV6<MV26)")
    w["wave_vol_state"] = cross
    return w


def run_full_pipeline(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    d = add_ma_system(df)
    d = add_volume_system(d)
    d = add_pattern_signals(d)
    w = compute_weekly_wave(df)

    last = d.iloc[-1]
    p_low = float(d["low"].min())
    q_high = float(d["high"].max())
    recent_signals = d[d["vp_signals"] != ""].tail(10)[["date", "close", "vol_level", "vp_signals"]].copy()
    recent_signals["date"] = recent_signals["date"].dt.strftime("%Y-%m-%d")

    summary = {
        "latest_date": last["date"].strftime("%Y-%m-%d"),
        "close": round(float(last["close"]), 2),
        "ma_regime": last["ma_regime"],
        "MA21": round(float(last["MA21"]), 2) if pd.notna(last["MA21"]) else None,
        "MA21_next_deduct": round(float(last["MA21_next_deduct"]), 2) if pd.notna(last["MA21_next_deduct"]) else None,
        "MA65": round(float(last["MA65"]), 2) if pd.notna(last["MA65"]) else None,
        "MA65_next_deduct": round(float(last["MA65_next_deduct"]), 2) if pd.notna(last["MA65_next_deduct"]) else None,
        "vol_ratio": round(float(last["vol_ratio"]), 2) if pd.notna(last["vol_ratio"]) else None,
        "vol_level": last["vol_level"],
        "vol_tide": last["vol_tide"],
        "weekly_wave_state": w.iloc[-1]["wave_vol_state"] if len(w) else "",
        "range_low": round(p_low, 2),
        "range_high": round(q_high, 2),
        "retracement_levels": golden_retracement(p_low, q_high, "long"),
        "recent_signals": recent_signals.to_dict(orient="records"),
    }
    return d, w, summary


if __name__ == "__main__":
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "aapl_sample.csv"
    df_in = load_ohlcv_csv(csv_path)
    daily_df, weekly_df, report = run_full_pipeline(df_in)
    print(json.dumps(report, ensure_ascii=False, indent=2))

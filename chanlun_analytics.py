"""
《教你炒股票108课（缠论）》纯标准库量化结构引擎（零第三方依赖）
核心覆盖：
1. K线包含关系处理（merge_kline_inclusions，严格按趋势方向“高高/低低”合并）
2. 顶底分型识别与强弱分级（detect_fractals，含强顶/强底分型判定）
3. 严格笔（老笔，顶底间至少1根独立合并K线）与新笔划分（build_strokes）
4. 特征序列线段划分（build_segments，覆盖第一种无缺口与第二种有缺口破坏）
5. 笔中枢检测与延伸/升级提示（detect_zhongshu，[ZD, ZG] 与 [DD, GG]）
6. MACD(12,26,9) 面积/峰值力度与背驰判定（趋势背驰 vs 盘整背驰，严格遵守“没有趋势，没有趋势背驰”）
7. 一/二/三类买卖点与相对中枢位置（analyze_chanlun）
"""
from typing import Any, Dict, List, Optional


def _to_bar(b: Dict[str, Any], idx: int) -> Dict[str, Any]:
    return {
        "idx": idx,
        "date": str(b.get("date", idx)),
        "open": float(b.get("open", b["close"])),
        "high": float(b["high"]),
        "low": float(b["low"]),
        "close": float(b["close"]),
        "volume": float(b.get("volume", 0.0) or 0.0),
    }


def merge_kline_inclusions(bars: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    缠论标准 K 线包含关系处理（第 62/65 课）：
    - 两根相邻 K 线若 (h1>=h2 and l1<=l2) or (h2>=h1 and l2<=l1)，则存在包含关系。
    - 方向判定：对比前一合并 K 线与更前一根非包含合并 K 线的高点；
      向上时取高高 (max(h), max(l))，向下时取低低 (min(h), min(l))。
    """
    if not bars:
        return []
    nbars = [_to_bar(b, i) for i, b in enumerate(bars)]
    merged: List[Dict[str, Any]] = []
    for b in nbars:
        if not merged:
            merged.append({
                "m_idx": 0,
                "raw_start_idx": b["idx"],
                "raw_end_idx": b["idx"],
                "high_idx": b["idx"],
                "low_idx": b["idx"],
                "date": b["date"],
                "high_date": b["date"],
                "low_date": b["date"],
                "open": b["open"],
                "high": b["high"],
                "low": b["low"],
                "close": b["close"],
                "volume": b["volume"],
                "merged_count": 1,
            })
            continue

        prev = merged[-1]
        cond_prev_in = (prev["high"] >= b["high"] and prev["low"] <= b["low"])
        cond_cur_in = (b["high"] >= prev["high"] and b["low"] <= prev["low"])
        if cond_prev_in or cond_cur_in:
            if len(merged) >= 2:
                pp = merged[-2]
                is_up = prev["high"] >= pp["high"]
            else:
                is_up = b["high"] >= prev["high"] or b["close"] >= prev["close"]

            if is_up:
                new_h = max(prev["high"], b["high"])
                new_l = max(prev["low"], b["low"])
            else:
                new_h = min(prev["high"], b["high"])
                new_l = min(prev["low"], b["low"])

            if b["high"] >= prev["high"]:
                prev["high_idx"] = b["idx"]
                prev["high_date"] = b["date"]
            if b["low"] <= prev["low"]:
                prev["low_idx"] = b["idx"]
                prev["low_date"] = b["date"]

            prev["high"] = new_h
            prev["low"] = new_l
            prev["raw_end_idx"] = b["idx"]
            prev["date"] = b["date"]
            prev["close"] = b["close"]
            prev["volume"] += b["volume"]
            prev["merged_count"] += 1
        else:
            merged.append({
                "m_idx": len(merged),
                "raw_start_idx": b["idx"],
                "raw_end_idx": b["idx"],
                "high_idx": b["idx"],
                "low_idx": b["idx"],
                "date": b["date"],
                "high_date": b["date"],
                "low_date": b["date"],
                "open": b["open"],
                "high": b["high"],
                "low": b["low"],
                "close": b["close"],
                "volume": b["volume"],
                "merged_count": 1,
            })
    return merged


def detect_fractals(merged: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    识别包含处理后的顶分型 (TOP) 与底分型 (BOT)，并按第 82 课判定强弱：
    - 强顶分型：第三根合并 K 线收盘价低于第一根低点
    - 强底分型：第三根合并 K 线收盘价高于第一根高点
    """
    fractals: List[Dict[str, Any]] = []
    if len(merged) < 3:
        return fractals
    for i in range(1, len(merged) - 1):
        k1, k2, k3 = merged[i - 1], merged[i], merged[i + 1]
        if k2["high"] > k1["high"] and k2["high"] > k3["high"] and k2["low"] > k1["low"] and k2["low"] > k3["low"]:
            strength = "强" if k3["close"] < k1["low"] else ("中" if k3["close"] < k2["low"] else "弱")
            fractals.append({
                "kind": "TOP",
                "m_idx": i,
                "raw_idx": k2["high_idx"],
                "date": k2["high_date"],
                "price": k2["high"],
                "low": k2["low"],
                "high": k2["high"],
                "strength": strength,
                "confirm_raw_idx": k3["raw_end_idx"],
            })
        elif k2["low"] < k1["low"] and k2["low"] < k3["low"] and k2["high"] < k1["high"] and k2["high"] < k3["high"]:
            strength = "强" if k3["close"] > k1["high"] else ("中" if k3["close"] > k2["high"] else "弱")
            fractals.append({
                "kind": "BOT",
                "m_idx": i,
                "raw_idx": k2["low_idx"],
                "date": k2["low_date"],
                "price": k2["low"],
                "low": k2["low"],
                "high": k2["high"],
                "strength": strength,
                "confirm_raw_idx": k3["raw_end_idx"],
            })
    return fractals


def build_strokes(merged: List[Dict[str, Any]], strict: bool = True) -> List[Dict[str, Any]]:
    """
    严格笔（老笔，默认 strict=True）与新笔划分：
    - 顶底分型交替；
    - 严格笔：顶底分型合并 K 线序号差 >= 4（即中间至少 1 根独立合并 K 线，共至少 5 根合并 K 线）；
    - 新笔：merged 序号差 >= 3；
    - 有效高低约束：顶分型高点须高于区间内所有最高点，底分型低点须低于区间内所有最低点（允许多次延伸刷新）。
    """
    fractals = detect_fractals(merged)
    if len(fractals) < 2:
        return []
    min_gap = 4 if strict else 3

    def _valid_pair(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
        if a["kind"] == b["kind"]:
            return False
        if b["m_idx"] - a["m_idx"] < min_gap:
            return False
        if a["kind"] == "BOT" and b["kind"] == "TOP":
            return b["price"] > a["price"] and all(merged[j]["high"] <= b["price"] for j in range(a["m_idx"], b["m_idx"] + 1)) and all(merged[j]["low"] >= a["price"] for j in range(a["m_idx"], b["m_idx"] + 1))
        if a["kind"] == "TOP" and b["kind"] == "BOT":
            return b["price"] < a["price"] and all(merged[j]["low"] >= b["price"] for j in range(a["m_idx"], b["m_idx"] + 1)) and all(merged[j]["high"] <= a["price"] for j in range(a["m_idx"], b["m_idx"] + 1))
        return False

    pivots: List[Dict[str, Any]] = []
    for f in fractals:
        if not pivots:
            pivots.append(dict(f))
            continue
        last = pivots[-1]
        if f["kind"] == last["kind"]:
            # 同向分型延伸：更新为更极值
            if (f["kind"] == "TOP" and f["price"] >= last["price"]) or (f["kind"] == "BOT" and f["price"] <= last["price"]):
                if len(pivots) >= 2:
                    prev = pivots[-2]
                    if (prev["kind"] == "BOT" and f["price"] > prev["price"]) or (prev["kind"] == "TOP" and f["price"] < prev["price"]):
                        pivots[-1] = dict(f)
                else:
                    pivots[-1] = dict(f)
        else:
            if _valid_pair(last, f):
                pivots.append(dict(f))
            else:
                # 若新反向分型不满足成笔间隔，检查它是否破坏了前一段（仅当倒数第2个同向被刷新）
                if len(pivots) >= 2:
                    prev2 = pivots[-2]
                    if f["kind"] == prev2["kind"]:
                        if (f["kind"] == "TOP" and f["price"] > prev2["price"]) or (f["kind"] == "BOT" and f["price"] < prev2["price"]):
                            # 只有当未确立新笔时回退检查
                            pass

    strokes: List[Dict[str, Any]] = []
    for i in range(len(pivots) - 1):
        a, b = pivots[i], pivots[i + 1]
        direction = "UP" if a["kind"] == "BOT" else "DN"
        strokes.append({
            "s_idx": i,
            "dir": direction,
            "start_date": a["date"],
            "end_date": b["date"],
            "start_idx": a["raw_idx"],
            "end_idx": b["raw_idx"],
            "start_m_idx": a["m_idx"],
            "end_m_idx": b["m_idx"],
            "start_price": a["price"],
            "end_price": b["price"],
            "high": max(a["price"], b["price"]),
            "low": min(a["price"], b["price"]),
            "end_strength": b["strength"],
            "confirmed": True,
        })
    return strokes


def _merge_feature_seq(elements: List[Dict[str, Any]], seg_dir: str) -> List[Dict[str, Any]]:
    """特征序列包含处理：向上线段考察向下笔（按向下方向合并低低），向下线段考察向上笔（按向上方向合并高高）。"""
    out: List[Dict[str, Any]] = []
    for el in elements:
        cur = dict(el)
        if not out:
            out.append(cur)
            continue
        prev = out[-1]
        if (prev["high"] >= cur["high"] and prev["low"] <= cur["low"]) or (cur["high"] >= prev["high"] and cur["low"] <= prev["low"]):
            if seg_dir == "UP":
                # 向上线段的特征序列是向下笔，按向下合并取低低
                prev["high"] = min(prev["high"], cur["high"])
                prev["low"] = min(prev["low"], cur["low"])
            else:
                prev["high"] = max(prev["high"], cur["high"])
                prev["low"] = max(prev["low"], cur["low"])
            if cur["end_idx"] > prev["end_idx"]:
                prev["end_idx"] = cur["end_idx"]
                prev["end_date"] = cur["end_date"]
        else:
            out.append(cur)
    return out


def build_segments(strokes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    简化严格特征序列线段划分（第 65/67/71 课）：
    - 一条线段至少由 3 笔组成且前 3 笔必有价格重叠；
    - 特征序列分型确认线段终结（支持第一种无缺口破坏与第二种缺口回补破坏）。
    """
    if len(strokes) < 3:
        return []
    segments: List[Dict[str, Any]] = []
    start = 0
    while start + 2 < len(strokes):
        s0, s1, s2 = strokes[start], strokes[start + 1], strokes[start + 2]
        seg_dir = s0["dir"]
        # 收集同向/反向特征序列（标准特征序列取与线段方向相反的笔）
        best_end = None
        i = start + 3
        feat_raw: List[Dict[str, Any]] = []
        # 先把第 1 个反向笔放入特征序列
        feat_raw.append({
            "high": s1["high"], "low": s1["low"],
            "start_s": s1["s_idx"], "end_s": s1["s_idx"],
            "start_idx": s1["start_idx"], "end_idx": s1["end_idx"],
            "start_date": s1["start_date"], "end_date": s1["end_date"],
        })
        while i < len(strokes):
            st = strokes[i]
            if st["dir"] != seg_dir:
                feat_raw.append({
                    "high": st["high"], "low": st["low"],
                    "start_s": st["s_idx"], "end_s": st["s_idx"],
                    "start_idx": st["start_idx"], "end_idx": st["end_idx"],
                    "start_date": st["start_date"], "end_date": st["end_date"],
                })
                if len(feat_raw) >= 3:
                    mf = _merge_feature_seq(feat_raw, seg_dir)
                    if len(mf) >= 3:
                        # 检查倒数三元素是否构成顶/底分型
                        f1, f2, f3 = mf[-3], mf[-2], mf[-1]
                        if seg_dir == "UP" and f2["high"] > f1["high"] and f2["high"] > f3["high"]:
                            # 第一种情况：f1 与 f2 无缺口，直接确认；第二种情况：后续出现跌破
                            has_gap = f2["low"] > f1["high"]
                            if not has_gap or f3["low"] < f1["low"]:
                                best_end = f2["start_s"] - 1
                                break
                        elif seg_dir == "DN" and f2["low"] < f1["low"] and f2["low"] < f3["low"]:
                            has_gap = f2["high"] < f1["low"]
                            if not has_gap or f3["high"] > f1["high"]:
                                best_end = f2["start_s"] - 1
                                break
            i += 1

        if best_end is None or best_end < start + 2:
            # 未被破坏的当前线段，延伸至最极值点或末尾
            last_same = [k for k in range(start, len(strokes)) if strokes[k]["dir"] == seg_dir]
            end_s = last_same[-1] if last_same else len(strokes) - 1
            segments.append({
                "seg_idx": len(segments),
                "dir": seg_dir,
                "start_s": start,
                "end_s": end_s,
                "start_date": strokes[start]["start_date"],
                "end_date": strokes[end_s]["end_date"],
                "start_idx": strokes[start]["start_idx"],
                "end_idx": strokes[end_s]["end_idx"],
                "start_price": strokes[start]["start_price"],
                "end_price": strokes[end_s]["end_price"],
                "high": max(strokes[k]["high"] for k in range(start, end_s + 1)),
                "low": min(strokes[k]["low"] for k in range(start, end_s + 1)),
                "confirmed": False,
            })
            break
        else:
            segments.append({
                "seg_idx": len(segments),
                "dir": seg_dir,
                "start_s": start,
                "end_s": best_end,
                "start_date": strokes[start]["start_date"],
                "end_date": strokes[best_end]["end_date"],
                "start_idx": strokes[start]["start_idx"],
                "end_idx": strokes[best_end]["end_idx"],
                "start_price": strokes[start]["start_price"],
                "end_price": strokes[best_end]["end_price"],
                "high": max(strokes[k]["high"] for k in range(start, best_end + 1)),
                "low": min(strokes[k]["low"] for k in range(start, best_end + 1)),
                "confirmed": True,
            })
            start = best_end + 1
    return segments


def detect_zhongshu(strokes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    笔中枢识别（第 17/20 课）：
    - 由至少三笔连续有重叠的笔构成，中枢区间 [ZD, ZG] = [max(l1,l2,l3), min(h1,h2,h3)]，且 ZG > ZD；
    - 精确区分核心中枢 [start_s..core_end]、离开笔 leave_s (=j-1) 与第一笔完全脱离的回踩/反抽笔 retest_s (=j)。
    """
    zss: List[Dict[str, Any]] = []
    i = 0
    while i + 2 < len(strokes):
        s1, s2, s3 = strokes[i], strokes[i + 1], strokes[i + 2]
        zg = min(s1["high"], s2["high"], s3["high"])
        zd = max(s1["low"], s2["low"], s3["low"])
        if zg > zd:
            j = i + 3
            while j < len(strokes):
                sj = strokes[j]
                if sj["high"] >= zd and sj["low"] <= zg:
                    j += 1
                else:
                    break
            leave_idx = j - 1
            retest_idx = j if j < len(strokes) else None
            core_end = (leave_idx - 1) if (retest_idx is not None and leave_idx > i + 2) else leave_idx
            gg = max(strokes[k]["high"] for k in range(i, core_end + 1))
            dd = min(strokes[k]["low"] for k in range(i, core_end + 1))
            cnt = core_end - i + 1
            entry_dir = strokes[i - 1]["dir"] if i > 0 else s1["dir"]
            zss.append({
                "zs_idx": len(zss),
                "start_s": i,
                "end_s": core_end,
                "entry_s": i - 1 if i > 0 else None,
                "leave_s": leave_idx,
                "retest_s": retest_idx,
                "exit_s": retest_idx,
                "start_date": s1["start_date"],
                "end_date": strokes[core_end]["end_date"],
                "start_idx": s1["start_idx"],
                "end_idx": strokes[core_end]["end_idx"],
                "zg": zg,
                "zd": zd,
                "gg": gg,
                "dd": dd,
                "stroke_count": cnt,
                "entry_dir": entry_dir,
                "level_hint": "中枢扩展/升级(>=9笔)" if cnt >= 9 else "本级别笔中枢",
            })
            i = retest_idx if retest_idx is not None else j + 1
        else:
            i += 1
    return zss


def compute_macd(bars: List[Dict[str, Any]], fast: int = 12, slow: int = 26, sig: int = 9) -> Dict[str, List[float]]:
    closes = [float(b["close"]) for b in bars]
    if not closes:
        return {"dif": [], "dea": [], "hist": []}

    def _ema(arr: List[float], period: int) -> List[float]:
        k = 2.0 / (period + 1.0)
        out = [arr[0]]
        for x in arr[1:]:
            out.append(x * k + out[-1] * (1.0 - k))
        return out

    ef = _ema(closes, fast)
    es = _ema(closes, slow)
    dif = [a - b for a, b in zip(ef, es)]
    dea = _ema(dif, sig)
    hist = [2.0 * (d - e) for d, e in zip(dif, dea)]
    return {"dif": dif, "dea": dea, "hist": hist}


def _stroke_macd_power(stroke: Dict[str, Any], macd: Dict[str, List[float]]) -> Dict[str, float]:
    s_i = max(0, stroke["start_idx"])
    e_i = min(len(macd["hist"]) - 1, stroke["end_idx"])
    if e_i < s_i or not macd["hist"]:
        return {"area": 0.0, "peak": 0.0, "dif_end": 0.0}
    sub_h = macd["hist"][s_i : e_i + 1]
    if stroke["dir"] == "UP":
        area = sum(h for h in sub_h if h > 0)
        peak = max((h for h in sub_h if h > 0), default=0.0)
    else:
        area = sum(abs(h) for h in sub_h if h < 0)
        peak = max((abs(h) for h in sub_h if h < 0), default=0.0)
    return {"area": area, "peak": peak, "dif_end": macd["dif"][e_i]}


def _classify_trend(zss: List[Dict[str, Any]]) -> str:
    if not zss:
        return "笔延伸(尚无中枢)"
    if len(zss) == 1:
        return "中枢盘整(1个中枢)"
    a, b = zss[-2], zss[-1]
    # 严格不重叠判断（第 17/20 课：至少两个同向且不重叠的走势中枢）
    if b["zd"] > a["zg"]:
        return "上涨趋势(>=2不重叠中枢)"
    if b["zg"] < a["zd"]:
        return "下跌趋势(>=2不重叠中枢)"
    if b["dd"] > a["gg"]:
        return "强上涨趋势(波动无重叠)"
    if b["gg"] < a["dd"]:
        return "强下跌趋势(波动无重叠)"
    return "中枢扩展震荡(中枢重叠升级)"


def analyze_chanlun(bars: List[Dict[str, Any]], label: str = "1D", strict_pen: bool = True) -> Dict[str, Any]:
    """
    对任意周期 K 线（日线 / 1H / 15m）执行完整缠论结构诊断。
    """
    if not bars or len(bars) < 5:
        return {
            "label": label,
            "enough_data": False,
            "merged_count": len(bars or []),
            "fractals": [],
            "strokes": [],
            "segments": [],
            "zhongshus": [],
            "structure": "数据不足(<5根K线)",
            "active_zs": None,
            "price_zone": "N/A",
            "divergence": "无",
            "bsp_signals": [],
            "summary": f"{label}缠论: 数据不足",
            "short_tag": "数据不足",
        }

    last_close = float(bars[-1]["close"])
    merged = merge_kline_inclusions(bars)
    fractals = detect_fractals(merged)
    strokes = build_strokes(merged, strict=strict_pen)
    segments = build_segments(strokes)
    zss = detect_zhongshu(strokes)
    macd = compute_macd(bars)

    # 给每一笔附带 MACD 力度
    for st in strokes:
        pw = _stroke_macd_power(st, macd)
        st["macd_area"] = round(pw["area"], 4)
        st["macd_peak"] = round(pw["peak"], 4)
        st["dif_end"] = round(pw["dif_end"], 4)

    structure = _classify_trend(zss)
    active_zs = zss[-1] if zss else None
    is_trend = structure.startswith("上涨趋势") or structure.startswith("下跌趋势") or structure.startswith("强上涨") or structure.startswith("强下跌")

    price_zone = "无中枢参考"
    if active_zs:
        if last_close > active_zs["zg"]:
            price_zone = f"中枢上方(>ZG {active_zs['zg']:.2f})"
        elif last_close < active_zs["zd"]:
            price_zone = f"中枢下方(<ZD {active_zs['zd']:.2f})"
        else:
            price_zone = f"中枢内震荡([{active_zs['zd']:.2f}-{active_zs['zg']:.2f}])"

    divergence = "无明显背驰"
    bsp_signals: List[Dict[str, Any]] = []

    # 判定背驰与一/二/三类买卖点（附 CALL / PUT 标签）
    if active_zs:
        lv_idx = active_zs["leave_s"]
        rt_idx = active_zs["retest_s"]
        en_idx = active_zs["entry_s"]
        z_start = active_zs["start_s"]
        leave_s = strokes[lv_idx] if lv_idx is not None and lv_idx < len(strokes) else None

        if leave_s:
            ref_idx = None
            if en_idx is not None and strokes[en_idx]["dir"] == leave_s["dir"]:
                ref_idx = en_idx
            elif z_start >= 2 and strokes[z_start - 2]["dir"] == leave_s["dir"]:
                ref_idx = z_start - 2
            if ref_idx is not None and ref_idx != lv_idx:
                ref_s = strokes[ref_idx]
                weaker = (ref_s["macd_area"] > 0 and leave_s["macd_area"] < ref_s["macd_area"] * 0.90) or (ref_s["macd_peak"] > 0 and leave_s["macd_peak"] < ref_s["macd_peak"] * 0.90)
                if leave_s["dir"] == "UP" and leave_s["high"] > active_zs["gg"] and weaker:
                    if is_trend and structure.startswith(("上涨趋势", "强上涨")):
                        divergence = "趋势顶背驰(PUT·1卖)"
                        bsp_signals.append({"type": "1S", "label": "PUT·1卖(趋势顶背驰)", "date": leave_s["end_date"], "price": leave_s["end_price"], "s_idx": leave_s["s_idx"]})
                    else:
                        divergence = "盘整顶背驰(止盈非1卖)"
                        bsp_signals.append({"type": "PB_TOP", "label": "止盈·盘顶背(注意回拉ZG转CALL·3买)", "date": leave_s["end_date"], "price": leave_s["end_price"], "s_idx": leave_s["s_idx"]})
                elif leave_s["dir"] == "DN" and leave_s["low"] < active_zs["dd"] and weaker:
                    if is_trend and structure.startswith(("下跌趋势", "强下跌")):
                        divergence = "趋势底背驰(CALL·1买)"
                        bsp_signals.append({"type": "1B", "label": "CALL·1买(趋势底背驰)", "date": leave_s["end_date"], "price": leave_s["end_price"], "s_idx": leave_s["s_idx"]})
                    else:
                        divergence = "盘整底背驰(止盈非1买)"
                        bsp_signals.append({"type": "PB_BOT", "label": "止盈·盘底背(注意反抽ZD转PUT·3卖)", "date": leave_s["end_date"], "price": leave_s["end_price"], "s_idx": leave_s["s_idx"]})

        # 三类买卖点：离开笔 leave_s 突破 [ZD, ZG]，紧随回踩/反抽笔 rt_idx 不重入 [ZD, ZG]
        if leave_s and rt_idx is not None and rt_idx < len(strokes):
            s_retest = strokes[rt_idx]
            if leave_s["dir"] == "UP" and leave_s["high"] > active_zs["zg"] and s_retest["dir"] == "DN" and s_retest["low"] > active_zs["zg"]:
                bsp_signals.append({"type": "3B", "label": f"CALL·3买(回踩{s_retest['low']:.2f}>ZG {active_zs['zg']:.2f})", "date": s_retest["end_date"], "price": s_retest["end_price"], "s_idx": s_retest["s_idx"]})
            elif leave_s["dir"] == "DN" and leave_s["low"] < active_zs["zd"] and s_retest["dir"] == "UP" and s_retest["high"] < active_zs["zd"]:
                bsp_signals.append({"type": "3S", "label": f"PUT·3卖(反抽{s_retest['high']:.2f}<ZD {active_zs['zd']:.2f})", "date": s_retest["end_date"], "price": s_retest["end_price"], "s_idx": s_retest["s_idx"]})

        # 若出现过一买/一卖后的次级回调/反弹未破极值 -> CALL·2买 / PUT·2卖
        if leave_s and lv_idx is not None and lv_idx + 2 < len(strokes):
            s_c = strokes[lv_idx + 2]
            if any(x["type"] == "1B" for x in bsp_signals) and s_c["dir"] == "DN" and s_c["low"] > leave_s["low"]:
                bsp_signals.append({"type": "2B", "label": f"CALL·2买(次低{s_c['low']:.2f}>一买{leave_s['low']:.2f})", "date": s_c["end_date"], "price": s_c["end_price"], "s_idx": s_c["s_idx"]})
            if any(x["type"] == "1S" for x in bsp_signals) and s_c["dir"] == "UP" and s_c["high"] < leave_s["high"]:
                bsp_signals.append({"type": "2S", "label": f"PUT·2卖(次高{s_c['high']:.2f}<一卖{leave_s['high']:.2f})", "date": s_c["end_date"], "price": s_c["end_price"], "s_idx": s_c["s_idx"]})

    # 若无中枢但有至少 3 笔，做同向笔力度简单比较
    elif len(strokes) >= 3:
        last_s = strokes[-1]
        prev_same = strokes[-3]
        if last_s["dir"] == "UP" and last_s["high"] > prev_same["high"] and last_s["macd_area"] < prev_same["macd_area"] * 0.85:
            divergence = "笔间顶背离(无中枢, 仅警示)"
        elif last_s["dir"] == "DN" and last_s["low"] < prev_same["low"] and last_s["macd_area"] < prev_same["macd_area"] * 0.85:
            divergence = "笔间底背离(无中枢, 仅警示)"

    last_stroke = strokes[-1] if strokes else None
    last_fractal = fractals[-1] if fractals else None
    latest_3b = next((x for x in reversed(bsp_signals) if x["type"] == "3B"), None)
    latest_3s = next((x for x in reversed(bsp_signals) if x["type"] == "3S"), None)
    active_3b = bool(latest_3b and active_zs and last_close > active_zs["zg"])
    active_3s = bool(latest_3s and active_zs and last_close < active_zs["zd"])

    # 生成精简摘要标签（供批量扫描表格使用）
    arrow = "↑" if (last_stroke and last_stroke["dir"] == "UP") else ("↓" if last_stroke else "-")
    if active_3b:
        short_tag = f"笔{arrow}>ZG(CALL·3买)"
    elif active_3s:
        short_tag = f"笔{arrow}<ZD(PUT·3卖)"
    elif "趋势顶背驰" in divergence:
        short_tag = f"笔{arrow}(PUT·1卖)"
    elif "趋势底背驰" in divergence:
        short_tag = f"笔{arrow}(CALL·1买)"
    elif "盘整顶背驰" in divergence:
        short_tag = f"笔{arrow}止盈·盘顶"
    elif "盘整底背驰" in divergence:
        short_tag = f"笔{arrow}止盈·盘底"
    elif active_zs:
        if last_close > active_zs["zg"]:
            short_tag = f"笔{arrow}>ZG({active_zs['zg']:.2f})"
        elif last_close < active_zs["zd"]:
            short_tag = f"笔{arrow}<ZD({active_zs['zd']:.2f})"
        else:
            short_tag = f"笔{arrow}[{active_zs['zd']:.1f}-{active_zs['zg']:.1f}]"
    else:
        short_tag = f"笔{arrow}(无中枢)"

    frac_txt = f"{last_fractal['strength']}{'顶' if last_fractal['kind']=='TOP' else '底'}分型@{last_fractal['price']:.2f}({last_fractal['date']})" if last_fractal else "无"
    stroke_txt = f"{len(strokes)}笔/最新{arrow}({last_stroke['start_price']:.2f}->{last_stroke['end_price']:.2f})" if last_stroke else "暂未成笔"
    zs_txt = f"[{active_zs['zd']:.2f}-{active_zs['zg']:.2f}](波动{active_zs['dd']:.2f}..{active_zs['gg']:.2f}, {active_zs['stroke_count']}笔, {active_zs['level_hint']})" if active_zs else "无"
    bsp_txt = " / ".join(x["label"] for x in bsp_signals) if bsp_signals else "无"
    summary = f"{label}: {structure} | {stroke_txt} | {frac_txt} | 中枢{zs_txt} | 位置={price_zone} | 背驰={divergence} | 买卖点={bsp_txt}"

    return {
        "label": label,
        "enough_data": True,
        "merged_count": len(merged),
        "fractals": fractals,
        "strokes": strokes,
        "segments": segments,
        "zhongshus": zss,
        "macd": macd,
        "structure": structure,
        "active_zs": active_zs,
        "price_zone": price_zone,
        "divergence": divergence,
        "bsp_signals": bsp_signals,
        "active_3b": active_3b,
        "active_3s": active_3s,
        "last_stroke": last_stroke,
        "last_fractal": last_fractal,
        "summary": summary,
        "short_tag": short_tag,
    }

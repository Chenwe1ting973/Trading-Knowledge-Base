import json
import glob
import os
import csv
from collections import OrderedDict

BASE_DIR = r"D:\MyConfiguration\wei22.li\.gemini\antigravity\scratch\volume-price-kb"
VP_EXT_DIR = os.path.join(BASE_DIR, "extracted")
BOX_EXT_DIR = os.path.join(BASE_DIR, "box_book", "extracted")
OPT_EXT_DIR = os.path.join(BASE_DIR, "options_book", "extracted")
TUR_EXT_DIR = os.path.join(BASE_DIR, "turtle_book", "extracted")
CHAN_EXT_DIR = os.path.join(BASE_DIR, "chanlun_book", "extracted")
PLUGIN_KNOW_DIR = r"D:\MyConfiguration\wei22.li\.gemini\config\plugins\four-book-stock-copilot\knowledge"
AAPL_CSV = os.path.join(BASE_DIR, "aapl_sample.csv")
MSFT_CSV = os.path.join(BASE_DIR, "msft_sample.csv")
AMD_CSV = os.path.join(BASE_DIR, "amd_sample.csv")
KB_JSON = os.path.join(BASE_DIR, "kb_data.json")
KB_JS = os.path.join(BASE_DIR, "kb_data.js")
OPT_MD = os.path.join(BASE_DIR, "期权投资策略完整总结.md")
BOX_MD = os.path.join(BASE_DIR, "股价波动原理与箱体理论完整总结.md")
TUR_MD = os.path.join(BASE_DIR, "海龟交易法则完整总结.md")
CHAN_MD = os.path.join(BASE_DIR, "缠中说禅教你炒股票108课完整总结.md")

vp_files = sorted(glob.glob(os.path.join(VP_EXT_DIR, "chunk_*.json")))
box_files = sorted(glob.glob(os.path.join(BOX_EXT_DIR, "box_*.json")))
opt_files = sorted(glob.glob(os.path.join(OPT_EXT_DIR, "opt_*.json")))
tur_files = sorted(glob.glob(os.path.join(TUR_EXT_DIR, "turtle_*.json")))
chan_files = sorted(glob.glob(os.path.join(CHAN_EXT_DIR, "chan_*.json")))
assert len(vp_files) == 20, f"Expected 20 VP chunks, got {len(vp_files)}"
assert len(box_files) == 9, f"Expected 9 BOX chunks, got {len(box_files)}"
assert len(opt_files) == 17, f"Expected 17 OPT chunks, got {len(opt_files)}"
assert len(tur_files) == 6, f"Expected 6 TURTLE chunks, got {len(tur_files)}"
assert len(chan_files) == 9, f"Expected 9 CHAN chunks, got {len(chan_files)}"

chunks = []
all_indicators = []
all_cases = []
glossary_map = OrderedDict()

meta_full = {"vp": "", "box": "", "opt": "", "turtle": "", "chan": ""}

book_stats = {
    "vp": {"chunks": 0, "sections": 0, "indicators": 0, "cases": 0, "glossary": 0},
    "box": {"chunks": 0, "sections": 0, "indicators": 0, "cases": 0, "glossary": 0},
    "opt": {"chunks": 0, "sections": 0, "indicators": 0, "cases": 0, "glossary": 0},
    "turtle": {"chunks": 0, "sections": 0, "indicators": 0, "cases": 0, "glossary": 0},
    "chan": {"chunks": 0, "sections": 0, "indicators": 0, "cases": 0, "glossary": 0},
}

CHAN_CATS_SET = {
    "心态铁律与市场哲学",
    "均线吻与趋势背驰雏形",
    "分型、笔与线段形态学",
    "走势中枢、级别与走势终完美",
    "背驰动力学与区间套定位",
    "三类买卖点与中枢震荡操作",
    "同级别分解、多义性与资金管理",
}

def normalize_chan_cat(raw_cat):
    c = raw_cat.strip()
    if c in CHAN_CATS_SET:
        return c
    if any(k in c for k in ("心态", "哲学", "庄家", "理性", "看和干", "禅", "心理")):
        return "心态铁律与市场哲学"
    if any(k in c for k in ("吻", "均线", "女上位", "男上位", "G点", "早泄")):
        return "均线吻与趋势背驰雏形"
    if any(k in c for k in ("分型", "笔", "线段", "包含", "特征序列", "缺口")):
        return "分型、笔与线段形态学"
    if any(k in c for k in ("中枢", "级别", "完美", "延伸", "扩张", "升级", "走势类型")):
        return "走势中枢、级别与走势终完美"
    if any(k in c for k in ("背驰", "MACD", "区间套", "力度", "小转大", "表里")):
        return "背驰动力学与区间套定位"
    if any(k in c for k in ("买点", "卖点", "三类", "震荡", "防狼", "中阴", "利润率")):
        return "三类买卖点与中枢震荡操作"
    return "同级别分解、多义性与资金管理"

def normalize_turtle_cat(raw_cat, cid):
    c = raw_cat.strip()
    if cid == "turtle_06":
        if any(k in c for k in ("心理", "原则", "纪律")):
            return "海龟思维与交易心理"
        if any(k in c for k in ("波动率", "资金管理", "仓位")):
            return "资金管理与N值定仓"
        return "原版海龟实操法则"
    if any(k in c for k in ("心理", "思维", "市场状态")):
        return "海龟思维与交易心理"
    if any(k in c for k in ("优势", "不稳定", "支撑", "反趋势", "退出", "入市", "趋势跟踪与入市", "趋势过滤")):
        return "系统优势与交易时机"
    if any(k in c for k in ("N值", "资金管理", "头寸", "极端风险", "生存")):
        return "资金管理与N值定仓"
    if any(k in c for k in ("积木", "六大", "止损实证", "设计哲学")):
        return "海龟积木与六大系统"
    if any(k in c for k in ("回测", "过拟合", "蒙特卡洛", "防卫", "压力测试", "参数优化", "抽样", "审计")):
        return "回测验证与防卫系统"
    if any(k in c for k in ("风险", "回报", "绩效", "概率")):
        return "风险衡量与绩效指标"
    return "海龟思维与交易心理"

def normalize_turtle_sig(raw_sig):
    s = raw_sig.strip()
    if any(k in s for k in ("风控", "仓位", "止损", "红线", "警戒", "减仓", "禁入", "防破产")):
        return "风控/仓位管理"
    if any(k in s for k in ("看空", "卖点", "出货")):
        return "看空/出货警戒"
    if any(k in s for k in ("看多", "买点", "突破", "入市", "加仓", "趋势跟踪", "双向")):
        return "看多/买点"
    if any(k in s for k in ("出场", "退出", "平仓", "战术", "纪律", "过滤")):
        return "洗盘/持仓确认"
    return "中性/定位测量"

sec_idx = 0
ind_idx = 0
case_idx = 0


def ingest_book(files, book_id, book_name, id_prefix, meta_chunk_id):
    global sec_idx, ind_idx, case_idx
    seen_terms_book = set()
    for fpath in files:
        d = json.load(open(fpath, "r", encoding="utf-8"))
        cid = d["chunk_id"]
        if cid == meta_chunk_id and d.get("book_meta"):
            meta_full[book_id] = d.get("book_meta", "")

        book_stats[book_id]["chunks"] += 1
        norm_sections = []
        for s in d.get("sections", []):
            sec_idx += 1
            book_stats[book_id]["sections"] += 1
            norm_sections.append({
                "id": f"SEC-{sec_idx:03d}",
                "book_id": book_id,
                "book_name": book_name,
                "chunk_id": f"{book_id}:{cid}",
                "chapter": d["chapter"],
                "title": s["title"],
                "pages": s["pages"],
                "summary": s["summary"],
                "key_points": s.get("key_points", []),
                "formulas_or_rules": s.get("formulas_or_rules", []),
                "chart_diagrams": s.get("chart_diagrams", []),
            })

        chunks.append({
            "id": f"{book_id}:{cid}",
            "raw_id": cid,
            "book_id": book_id,
            "book_name": book_name,
            "chapter": d["chapter"],
            "section_desc": d["section_desc"],
            "pdf_pages": d["pdf_pages"],
            "overview": d["overview"],
            "sections": norm_sections,
        })

        for ind in d.get("indicators", []):
            ind_idx += 1
            book_stats[book_id]["indicators"] += 1
            cat_val = (
                normalize_turtle_cat(ind["category"], cid) if book_id == "turtle"
                else (normalize_chan_cat(ind["category"]) if book_id == "chan" else ind["category"])
            )
            sig_val = normalize_turtle_sig(ind["signal_type"]) if book_id in ("turtle", "chan") else ind["signal_type"]
            all_indicators.append({
                "id": f"{id_prefix}-{book_stats[book_id]['indicators']:03d}",
                "book_id": book_id,
                "book_name": book_name,
                "chunk_id": f"{book_id}:{cid}",
                "chapter": d["chapter"],
                "section_desc": d["section_desc"],
                "name": ind["name"],
                "category": cat_val,
                "signal_type": sig_val,
                "pages": ind["pages"],
                "definition": ind["definition"],
                "ohlcv_rules": ind["ohlcv_rules"],
                "action_guide": ind["action_guide"],
                "pitfalls": ind["pitfalls"],
            })

        for cs in d.get("case_studies", []):
            case_idx += 1
            book_stats[book_id]["cases"] += 1
            all_cases.append({
                "id": f"CASE-{case_idx:03d}",
                "book_id": book_id,
                "book_name": book_name,
                "chunk_id": f"{book_id}:{cid}",
                "chapter": d["chapter"],
                "section_desc": d["section_desc"],
                "stock_name": cs["stock_name"],
                "figure_ref": cs["figure_ref"],
                "key_lesson": cs["key_lesson"],
            })

        for g in d.get("glossary", []):
            term = g["term"].strip()
            meaning = g["meaning"].strip()
            if not term:
                continue
            seen_terms_book.add(term)
            key = f"{book_id}::{term}"
            if key not in glossary_map:
                glossary_map[key] = {
                    "term": term,
                    "book_id": book_id,
                    "book_name": book_name,
                    "meanings": [meaning],
                    "chapters": [d["chapter"]],
                }
            else:
                if meaning not in glossary_map[key]["meanings"]:
                    glossary_map[key]["meanings"].append(meaning)
                if d["chapter"] not in glossary_map[key]["chapters"]:
                    glossary_map[key]["chapters"].append(d["chapter"])
    book_stats[book_id]["glossary"] = len(seen_terms_book)


ingest_book(vp_files, "vp", "量价关系操作要诀", "VP", "01")
ingest_book(box_files, "box", "股价波动原理与箱体理论", "BOX", "box_01")
ingest_book(opt_files, "opt", "期权投资策略", "OPT", "opt_01")
ingest_book(tur_files, "turtle", "海龟交易法则", "TUR", "turtle_01")
ingest_book(chan_files, "chan", "教你炒股票108课（缠论）", "CHAN", "chan_01")

glossary_list = []
for i, (_, info) in enumerate(glossary_map.items(), 1):
    merged = info["meanings"][0]
    if len(info["meanings"]) > 1:
        extras = [m for m in info["meanings"][1:] if len(m) > 15]
        if extras:
            merged = merged + "\n【补充】" + "；".join(extras[:2])
    glossary_list.append({
        "id": f"GL-{i:03d}",
        "book_id": info["book_id"],
        "book_name": info["book_name"],
        "term": info["term"],
        "meaning": merged,
        "chapters": info["chapters"],
    })


def load_csv_bars(path):
    bars = []
    if not os.path.exists(path):
        return bars
    with open(path, "r", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        for row in r:
            bars.append({
                "date": row["Date"].strip()[:10],
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"]),
                "close": float(row["Close"]),
                "volume": int(float(row["Volume"])),
            })
    return bars


aapl_bars = load_csv_bars(AAPL_CSV)
msft_bars = load_csv_bars(MSFT_CSV)
amd_bars = load_csv_bars(AMD_CSV)

books_meta = [
    {
        "id": "vp",
        "short": "量价关系操作要诀",
        "title": "《量价关系操作要诀》",
        "author": "（台）黄韦中 著",
        "publisher": "地震出版社（2014年1月第1版）",
        "pages": 269,
        "role": "择时 · 空间测量 · 均线扣抵 · 八级量能潮 · 主力出货与洗盘识别",
        "stats": book_stats["vp"],
        "book_meta_full": meta_full["vp"],
    },
    {
        "id": "box",
        "short": "股价波动原理与箱体理论",
        "title": "《股价波动原理与箱体理论》",
        "author": "（台）黄韦中 著",
        "publisher": "地震出版社（2009年9月第1版）",
        "pages": 218,
        "role": "波动循环 · 调整与攻击判别 · 三段涨跌/哈兹法则 · 八大取箱与堆叠箱测幅 · K线停损停利与风控",
        "stats": book_stats["box"],
        "book_meta_full": meta_full["box"],
    },
    {
        "id": "opt",
        "short": "期权投资策略",
        "title": "《期权投资策略（原书第4版）》",
        "author": "（美）劳伦斯 G. 麦克米伦 著 / 郑学勤 译",
        "publisher": "机械工业出版社（2010年1月第1版）",
        "pages": 665,
        "role": "期权策略矩阵 · 合成套利 · 指数套保 · Black-Scholes · 波动率交易与 Greeks",
        "stats": book_stats["opt"],
        "book_meta_full": meta_full["opt"],
    },
    {
        "id": "turtle",
        "short": "海龟交易法则",
        "title": "《海龟交易法则（珍藏版）》",
        "author": "（美）柯蒂斯·费思 著 / 乔江涛 译",
        "publisher": "中信出版社（珍藏版 · 全14章+原版法则附录）",
        "pages": 260,
        "role": "破产风险防卫 · 20日ATR/N值动态定仓 · S1/S2唐奇安突破 · 0.5N加仓与2N止损 · E-Ratio/RAR%/蒙特卡洛回测",
        "stats": book_stats["turtle"],
        "book_meta_full": meta_full["turtle"],
    },
    {
        "id": "chan",
        "short": "教你炒股票108课（缠论）",
        "title": "《教你炒股票108课（缠论）》",
        "author": "缠中说禅",
        "publisher": "czsc108.com（2006.06–2008.08 原文 · 967答疑 · 230配图）",
        "pages": 540,
        "unit_label": "108课 + 967答疑",
        "role": "分型/笔/线段几何形态学 · 走势中枢与走势终完美 · MACD背驰与区间套 · 一二三类买卖点 · 同级别分解",
        "stats": book_stats["chan"],
        "book_meta_full": meta_full["chan"],
    },
]

kb = {
    "meta": {
        "title": "量价 × 箱体波动 × 缠论108课 × 期权策略 × 海龟法则 五书投研指标知识库",
        "total_pages": 269 + 218 + 665 + 260 + 540,
        "books": books_meta,
        "stats": {
            "books": 5,
            "chunks": len(chunks),
            "sections": sec_idx,
            "indicators": len(all_indicators),
            "cases": len(all_cases),
            "glossary": len(glossary_list),
        },
    },
    "chunks": chunks,
    "indicators": all_indicators,
    "cases": all_cases,
    "glossary": glossary_list,
    "sample_stocks": [
        {
            "symbol": "NASDAQ:AAPL",
            "name": "Apple Inc.",
            "source": "Google Finance (近 1 年真实日线)",
            "bars": aapl_bars,
        },
        {
            "symbol": "NASDAQ:MSFT",
            "name": "Microsoft Corp.",
            "source": "Google Finance (近 1 年真实日线)",
            "bars": msft_bars,
        },
        {
            "symbol": "NASDAQ:AMD",
            "name": "Advanced Micro Devices, Inc.",
            "source": "Yahoo Finance (近 1 年真实日线至 2026-12-04)",
            "bars": amd_bars,
        },
    ],
    "sample_stock": {
        "symbol": "NASDAQ:AAPL",
        "name": "Apple Inc.",
        "source": "Google Finance (近 1 年真实日线)",
        "bars": aapl_bars,
    },
}

with open(KB_JSON, "w", encoding="utf-8") as f:
    json.dump(kb, f, ensure_ascii=False, indent=2)

with open(KB_JS, "w", encoding="utf-8") as f:
    f.write("window.KB_DATA = " + json.dumps(kb, ensure_ascii=False, separators=(",", ":")) + ";\n")


def export_book_markdown(book_id, out_path, title_h1, subtitle_line, sec2_heading):
    b_chunks = [c for c in chunks if c["book_id"] == book_id]
    b_inds = [x for x in all_indicators if x["book_id"] == book_id]
    b_cases = [x for x in all_cases if x["book_id"] == book_id]
    b_gloss = [x for x in glossary_list if x["book_id"] == book_id]
    st = book_stats[book_id]

    md_lines = [
        f"# {title_h1}",
        "",
        "## 一、书目信息与全书架构",
        "",
        meta_full[book_id],
        "",
        f"> {subtitle_line}（{st['chunks']} 个分册、{st['sections']} 个结构化小节、{st['indicators']} 条量化规则与指标、{st['cases']} 个实战案例、{st['glossary']} 条专业术语）。已与其余四书深度融合进同目录交互式网页知识库 `index.html`。",
        "",
        "---",
        "",
        f"## 二、{sec2_heading}",
        "",
    ]

    for c in b_chunks:
        page_label = c["pdf_pages"] if book_id == "chan" else f"PDF 第 {c['pdf_pages']} 页"
        md_lines.append(f"### 分册 {c['raw_id']}｜{c['chapter']}：{c['section_desc']}（{page_label}）")
        md_lines.append("")
        md_lines.append(c["overview"])
        md_lines.append("")
        for s in c["sections"]:
            md_lines.append(f"#### {s['title']}（{s['pages']}）")
            md_lines.append(s["summary"])
            md_lines.append("")
            if s["key_points"]:
                md_lines.append("**核心要点：**")
                for kp in s["key_points"]:
                    md_lines.append(f"- {kp}")
                md_lines.append("")
            if s["formulas_or_rules"]:
                md_lines.append("**关键公式与量化规则：**")
                for fr in s["formulas_or_rules"]:
                    md_lines.append(f"- {fr}")
                md_lines.append("")
            if s["chart_diagrams"]:
                md_lines.append("**图表与走势要点：**")
                for cd in s["chart_diagrams"]:
                    md_lines.append(f"- {cd}")
                md_lines.append("")

    md_lines.extend([
        "---",
        "",
        f"## 三、全书核心指标、法则与操作模型索引（共 {len(b_inds)} 条）",
        "",
        "| 编号 | 规则/指标名称 | 分类 | 信号倾向 | 出处 |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])
    for ind in b_inds:
        md_lines.append(
            f"| `{ind['id']}` | {ind['name'].replace('|', '｜')} | {ind['category']} | {ind['signal_type']} | {ind['pages'].replace('|', '｜')} |"
        )

    md_lines.extend([
        "",
        "---",
        "",
        f"## 四、全书实战案例索引（共 {len(b_cases)} 例）",
        "",
        "| 编号 | 标的/案例 | 图号/出处 | 核心实战启示 |",
        "| :--- | :--- | :--- | :--- |",
    ])
    for cs in b_cases:
        lesson = cs["key_lesson"].replace("\n", " ").replace("|", "｜")
        md_lines.append(
            f"| `{cs['id']}` | {cs['stock_name'].replace('|', '｜')} | {cs['figure_ref'].replace('|', '｜')} | {lesson} |"
        )

    md_lines.extend([
        "",
        "---",
        "",
        f"## 五、全书核心术语速查表（共 {len(b_gloss)} 条）",
        "",
        "| 术语 | 释义 |",
        "| :--- | :--- |",
    ])
    for g in b_gloss:
        m = g["meaning"].replace("\n", " ").replace("|", "｜")
        md_lines.append(f"| **{g['term'].replace('|', '｜')}** | {m} |")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))
    return len(md_lines)


box_md_lines = export_book_markdown(
    "box",
    BOX_MD,
    "《股价波动原理与箱体理论》（黄韦中）218 页全书完整总结与实战规则手册",
    "本总结完整覆盖原书全部 **218 页**（4 章完整内容 + 结语）",
    "全书 4 章完整精要（股价波动原理 · 长线波段法则 · 箱体理论 · 买卖思维与风控）",
)

opt_md_lines = export_book_markdown(
    "opt",
    OPT_MD,
    "《期权投资策略（原书第4版）》（麦克米伦）665 页全书完整总结与策略手册",
    "本总结完整覆盖原书全部 **665 页**（42 章 + 5 份附录 + 术语表）",
    "全书 7 大部分 / 42 章 + 5 附录完整精要",
)

tur_md_lines = export_book_markdown(
    "turtle",
    TUR_MD,
    "《海龟交易法则（珍藏版）》（柯蒂斯·费思）全书完整总结与资金风控实战手册",
    "本总结完整覆盖原书全部 **14 章正文 + 引言/尾声 + 《附：原版海龟交易法则》完整实操手册**（约 260 页 · 13.2 万字 · 51 张原书图表）",
    "全书 14 章与原版海龟交易法则完整精要",
)

chan_md_lines = export_book_markdown(
    "chan",
    CHAN_MD,
    "《教你炒股票108课（缠论）》（缠中说禅）完整总结与量化规则手册",
    "本总结完整覆盖《教你炒股票》全部 **108 课正文 + 967 则缠师答疑 + 230 张原图**（2006.06–2008.08）",
    "全书 9 卷 / 108 课完整精要（市场哲学 · 均线吻 · 中枢创立 · 背驰动力学 · 分型笔线段 · 三类买卖点 · 同级别分解）",
)

import shutil
if os.path.isdir(PLUGIN_KNOW_DIR):
    shutil.copy2(KB_JS, os.path.join(PLUGIN_KNOW_DIR, "kb_data.js"))
    shutil.copy2(CHAN_MD, os.path.join(PLUGIN_KNOW_DIR, os.path.basename(CHAN_MD)))

print("Merged 5-Book KB successfully!")
print("Combined Stats:", json.dumps(kb["meta"]["stats"], ensure_ascii=False))
print("VP   Stats:", json.dumps(book_stats["vp"], ensure_ascii=False))
print("BOX  Stats:", json.dumps(book_stats["box"], ensure_ascii=False))
print("OPT  Stats:", json.dumps(book_stats["opt"], ensure_ascii=False))
print("TUR  Stats:", json.dumps(book_stats["turtle"], ensure_ascii=False))
print("CHAN Stats:", json.dumps(book_stats["chan"], ensure_ascii=False))
print(f"kb_data.json: {os.path.getsize(KB_JSON)//1024} KB")
print(f"kb_data.js:   {os.path.getsize(KB_JS)//1024} KB")
print(f"股价波动原理与箱体理论完整总结.md: {os.path.getsize(BOX_MD)//1024} KB ({box_md_lines} lines)")
print(f"期权投资策略完整总结.md: {os.path.getsize(OPT_MD)//1024} KB ({opt_md_lines} lines)")
print(f"海龟交易法则完整总结.md: {os.path.getsize(TUR_MD)//1024} KB ({tur_md_lines} lines)")
print(f"缠中说禅教你炒股票108课完整总结.md: {os.path.getsize(CHAN_MD)//1024} KB ({chan_md_lines} lines)")

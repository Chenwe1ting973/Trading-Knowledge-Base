import json
import glob
import os
import re
import csv
from collections import OrderedDict

BASE_DIR = r"D:\MyConfiguration\wei22.li\.gemini\antigravity\scratch\volume-price-kb"
EXT_DIR = os.path.join(BASE_DIR, "extracted")
AAPL_RAW = os.path.join(BASE_DIR, "aapl_history_raw.json")
AAPL_CSV = os.path.join(BASE_DIR, "aapl_sample.csv")
KB_JSON = os.path.join(BASE_DIR, "kb_data.json")
KB_JS = os.path.join(BASE_DIR, "kb_data.js")

files = sorted(glob.glob(os.path.join(EXT_DIR, "chunk_*.json")))
assert len(files) == 20, f"Expected 20 chunks, found {len(files)}"

chunks = []
all_indicators = []
all_cases = []
glossary_map = OrderedDict()
book_meta = ""

ind_idx = 0
case_idx = 0
sec_idx = 0

for fpath in files:
    with open(fpath, "r", encoding="utf-8") as f:
        d = json.load(f)
    cid = d["chunk_id"]
    if cid == "01":
        book_meta = d.get("book_meta", "")

    # Normalize sections
    norm_sections = []
    for s in d.get("sections", []):
        sec_idx += 1
        norm_sections.append({
            "id": f"SEC-{sec_idx:03d}",
            "chunk_id": cid,
            "chapter": d["chapter"],
            "title": s["title"],
            "pages": s["pages"],
            "summary": s["summary"],
            "key_points": s.get("key_points", []),
            "formulas_or_rules": s.get("formulas_or_rules", []),
            "chart_diagrams": s.get("chart_diagrams", []),
        })

    chunks.append({
        "id": cid,
        "chapter": d["chapter"],
        "section_desc": d["section_desc"],
        "pdf_pages": d["pdf_pages"],
        "overview": d["overview"],
        "sections": norm_sections,
    })

    for ind in d.get("indicators", []):
        ind_idx += 1
        all_indicators.append({
            "id": f"IND-{ind_idx:03d}",
            "chunk_id": cid,
            "chapter": d["chapter"],
            "section_desc": d["section_desc"],
            "name": ind["name"],
            "category": ind["category"],
            "signal_type": ind["signal_type"],
            "pages": ind["pages"],
            "definition": ind["definition"],
            "ohlcv_rules": ind["ohlcv_rules"],
            "action_guide": ind["action_guide"],
            "pitfalls": ind["pitfalls"],
        })

    for cs in d.get("case_studies", []):
        case_idx += 1
        all_cases.append({
            "id": f"CASE-{case_idx:03d}",
            "chunk_id": cid,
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
        if term not in glossary_map:
            glossary_map[term] = {
                "term": term,
                "meanings": [meaning],
                "chapters": [d["chapter"]],
                "chunks": [cid],
            }
        else:
            if meaning not in glossary_map[term]["meanings"]:
                glossary_map[term]["meanings"].append(meaning)
            if d["chapter"] not in glossary_map[term]["chapters"]:
                glossary_map[term]["chapters"].append(d["chapter"])
            if cid not in glossary_map[term]["chunks"]:
                glossary_map[term]["chunks"].append(cid)

glossary_list = []
for i, (term, info) in enumerate(glossary_map.items(), 1):
    # Keep concise combined meaning
    merged = info["meanings"][0]
    if len(info["meanings"]) > 1:
        extras = [m for m in info["meanings"][1:] if len(m) > 15]
        if extras:
            merged = merged + "\n【补充】" + "；".join(extras[:2])
    glossary_list.append({
        "id": f"GL-{i:03d}",
        "term": term,
        "meaning": merged,
        "chapters": info["chapters"],
        "chunks": info["chunks"],
    })

# Parse AAPL sample data from Google Sheets export
def parse_num(s):
    s = str(s).strip().replace("$", "").replace(",", "")
    return float(s)

aapl_rows = []
with open(AAPL_RAW, "r", encoding="utf-8-sig") as f:
    raw = json.load(f)

for r in raw[1:]:
    if len(r) < 6 or not r[0]:
        continue
    aapl_rows.append({
        "date": str(r[0]).strip()[:10],
        "open": round(parse_num(r[1]), 4),
        "high": round(parse_num(r[2]), 4),
        "low": round(parse_num(r[3]), 4),
        "close": round(parse_num(r[4]), 4),
        "volume": int(round(parse_num(r[5]))),
    })

# Export AAPL CSV for user's Python scripts / drag-and-drop testing
with open(AAPL_CSV, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["Date", "Open", "High", "Low", "Close", "Volume"])
    for row in aapl_rows:
        writer.writerow([row["date"], row["open"], row["high"], row["low"], row["close"], row["volume"]])

kb = {
    "meta": {
        "title": "《量价关系操作要诀》股票投研指标知识库",
        "book_title": "量价关系操作要诀",
        "author": "（台湾）黄韦中",
        "publisher": "地震出版社（2014年1月第1版）",
        "total_pages": 269,
        "book_meta_full": book_meta,
        "stats": {
            "chunks": len(chunks),
            "sections": sec_idx,
            "indicators": len(all_indicators),
            "cases": len(all_cases),
            "glossary": len(glossary_list),
            "sample_bars": len(aapl_rows),
        },
    },
    "chunks": chunks,
    "indicators": all_indicators,
    "cases": all_cases,
    "glossary": glossary_list,
    "sample_stock": {
        "symbol": "NASDAQ:AAPL",
        "name": "Apple Inc.",
        "source": "Google Finance (近 1 年真实日线)",
        "bars": aapl_rows,
    },
}

with open(KB_JSON, "w", encoding="utf-8") as f:
    json.dump(kb, f, ensure_ascii=False, indent=2)

# Compact JS payload for zero-CORS offline file:// loading
js_payload = "window.KB_DATA = " + json.dumps(kb, ensure_ascii=False, separators=(",", ":")) + ";\n"
with open(KB_JS, "w", encoding="utf-8") as f:
    f.write(js_payload)

print("Built KB successfully!")
print("Stats:", json.dumps(kb["meta"]["stats"], ensure_ascii=False))
print(f"kb_data.json: {os.path.getsize(KB_JSON)//1024} KB")
print(f"kb_data.js:   {os.path.getsize(KB_JS)//1024} KB")
print(f"aapl_sample.csv: {len(aapl_rows)} rows ({aapl_rows[0]['date']} -> {aapl_rows[-1]['date']})")

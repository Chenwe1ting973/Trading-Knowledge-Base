import json
import os

base = r"D:\MyConfiguration\wei22.li\.gemini\antigravity\scratch\volume-price-kb"
kb = json.load(open(os.path.join(base, "kb_data.json"), encoding="utf-8"))
st = kb["meta"]["stats"]

lines = [
    "# 《量价关系操作要诀》（黄韦中）269 页全书完整总结与投研指标手册",
    "",
    "## 一、版本信息与全书架构",
    "",
    kb["meta"]["book_meta_full"],
    "",
    f"> 本总结完整覆盖全书 **{kb['meta']['total_pages']} 页**（{st['chunks']} 个分册、{st['sections']} 个小节、{st['indicators']} 条投研指标、{st['cases']} 个实战案例、{st['glossary']} 条专业术语）。双击同目录 `index.html` 可打开交互式网页知识库与股票 CSV 实时诊断工作台。",
    "",
    "---",
    "",
    "## 二、全书核心投研参数速查",
    "",
    "- **日线均线体系**：中短期 `10MA / 21MA / 65MA`，中长期 `65MA / 130MA / 260MA`（辅以均线斜率、正负乖离率、次日扣抵价 `Close[t - N + 1]` 判定助涨/助跌）。",
    "- **日线均量与量潮**：`5MV / 21MV`，划分量潮多头（趋势量增盘 / 趋势量缩盘）、量潮空头（趋势量缩盘 / 趋势量增盘）、量潮空转多（金叉）与量潮多转空（死叉）。",
    "- **单日量比八级分类**（`R = Volume[t] / Volume[t-1]`）：量暴增 (`>2.0x`)、量急增/攻击量 (`1.6~2.0x`)、量增 (`1.3~1.6x`)、量微增 (`1.0~1.3x`)、量微缩 (`0.7~1.0x`)、量缩 (`0.5~0.7x`)、量急缩 (`0.25~0.5x`)、量窒息 (`<=0.25x`)。",
    "- **周线波浪体系**：价格均线 `6MA / 13MA / 26MA / 52MA / 104MA`；核心波浪均量 `6MV / 26MV`（原书明确强调不宜任意改动）。",
    "- **黄金螺旋测幅与回档**：多头目标 `P + (Q - P) × {1.618, 2.0, 2.618, 3.236, 4.236, 5.236, 6.854}`；杠杆 N 型目标 `R + (Q - P) × {0.618, 1.0, 1.618}`；黄金比例空间回档 `Q - (Q - P) × {0.236, 0.382, 0.5, 0.618, 0.764}`。",
    "",
    "---",
    "",
    "## 三、全书 20 分册 / 104 小节完整精要",
    "",
]

for c in kb["chunks"]:
    lines.append(f"### 分册 {c['id']}｜{c['chapter']}：{c['section_desc']}（PDF 第 {c['pdf_pages']} 页）")
    lines.append("")
    lines.append(c["overview"])
    lines.append("")
    for s in c["sections"]:
        lines.append(f"#### {s['title']}（{s['pages']}）")
        lines.append(s["summary"])
        lines.append("")
        if s["key_points"]:
            lines.append("**核心要点：**")
            for kp in s["key_points"]:
                lines.append(f"- {kp}")
            lines.append("")
        if s["formulas_or_rules"]:
            lines.append("**原书公式与规则：**")
            for fr in s["formulas_or_rules"]:
                lines.append(f"- {fr}")
            lines.append("")
        if s["chart_diagrams"]:
            lines.append("**K 线图解要点：**")
            for cd in s["chart_diagrams"]:
                lines.append(f"- {cd}")
            lines.append("")

lines.append("---")
lines.append("")
lines.append("## 四、核心投研指标目录索引（244 条）")
lines.append("")
lines.append("| 编号 | 指标/形态名称 | 分类 | 信号方向 | 出处 |")
lines.append("| :--- | :--- | :--- | :--- | :--- |")
for ind in kb["indicators"]:
    name = ind["name"].replace("|", "｜")
    pages = ind["pages"].replace("|", "｜")
    lines.append(f"| `{ind['id']}` | {name} | {ind['category']} | {ind['signal_type']} | {pages} |")

md_path = os.path.join(base, "全书完整总结.md")
with open(md_path, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print("Wrote 全书完整总结.md:", os.path.getsize(md_path) // 1024, "KB", "lines:", len(lines))

import os, json, zipfile, xml.etree.ElementTree as ET, re
from html.parser import HTMLParser

EPUB_PATH = r"D:\MyConfiguration\wei22.li\Downloads\海龟交易法则（珍藏版）+(中信金融投资经典系列)+(（美）费思+[（美）费思])+(Z-Library).epub"
OUT_ROOT = r"D:\MyConfiguration\wei22.li\.gemini\antigravity\scratch\volume-price-kb\turtle_book"
CH_DIR = os.path.join(OUT_ROOT, "chapters")
IMG_DIR = os.path.join(OUT_ROOT, "images")
os.makedirs(CH_DIR, exist_ok=True)
os.makedirs(IMG_DIR, exist_ok=True)

class CleanHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines = []
        self.buf = []
        self.skip = False
        self.in_table = False
        self.cur_row = []
        self.cur_cell = []
        self.in_cell = False
    def flush(self):
        s = "".join(self.buf).strip()
        s = re.sub(r"[ \t]+", " ", s)
        if s:
            self.lines.append(s)
        self.buf = []
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip = True
        elif tag in ("p", "div", "h1", "h2", "h3", "h4", "li", "blockquote"):
            self.flush()
            if tag == "h1": self.buf.append("# ")
            elif tag == "h2": self.buf.append("## ")
            elif tag == "h3": self.buf.append("### ")
        elif tag == "br":
            self.buf.append("\n")
        elif tag == "table":
            self.flush()
            self.in_table = True
        elif tag == "tr" and self.in_table:
            self.cur_row = []
        elif tag in ("td", "th") and self.in_table:
            self.in_cell = True
            self.cur_cell = []
        elif tag == "img":
            d = dict(attrs)
            src = d.get("src", "")
            alt = d.get("alt", "")
            if src:
                self.flush()
                self.lines.append(f"[图: {os.path.basename(src)} {alt}]".strip())
    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = False
        elif tag in ("p", "div", "h1", "h2", "h3", "h4", "li", "blockquote"):
            self.flush()
        elif tag in ("td", "th") and self.in_table:
            self.in_cell = False
            self.cur_row.append(re.sub(r"\s+", " ", "".join(self.cur_cell)).strip())
        elif tag == "tr" and self.in_table:
            if any(self.cur_row):
                self.lines.append("| " + " | ".join(self.cur_row) + " |")
        elif tag == "table":
            self.in_table = False
    def handle_data(self, data):
        if self.skip:
            return
        if self.in_cell:
            self.cur_cell.append(data)
        else:
            self.buf.append(data)

with zipfile.ZipFile(EPUB_PATH, "r") as z:
    names = z.namelist()
    # Extract images
    img_count = 0
    for n in names:
        if re.search(r"\.(png|jpe?g|gif|svg|webp)$", n, re.I):
            out_img = os.path.join(IMG_DIR, os.path.basename(n))
            with open(out_img, "wb") as f:
                f.write(z.read(n))
            img_count += 1

    container = ET.fromstring(z.read("META-INF/container.xml"))
    opf_path = container.find(".//{*}rootfile").attrib["full-path"]
    opf_dir = os.path.dirname(opf_path)
    opf = ET.fromstring(z.read(opf_path))

    manifest = {}
    for item in opf.findall(".//{*}manifest/{*}item"):
        manifest[item.attrib["id"]] = (item.attrib["href"], item.attrib.get("media-type", ""))
    spine_ids = [ir.attrib["idref"] for ir in opf.findall(".//{*}spine/{*}itemref")]

    # TOC titles
    toc_map = {}
    ncx_items = [href for href, mt in manifest.values() if "ncx" in mt or href.endswith(".ncx")]
    if ncx_items:
        ncx_path = os.path.normpath(os.path.join(opf_dir, ncx_items[0])).replace("\\", "/")
        ncx = ET.fromstring(z.read(ncx_path))
        def walk_nav(node):
            for np in node.findall("{*}navPoint"):
                lbl = "".join(np.find("{*}navLabel/{*}text").itertext()).strip() if np.find("{*}navLabel/{*}text") is not None else ""
                src = np.find("{*}content").attrib.get("src", "") if np.find("{*}content") is not None else ""
                base_src = src.split("#")[0]
                toc_map.setdefault(base_src, []).append(lbl)
                walk_nav(np)
        navMap = ncx.find("{*}navMap")
        if navMap is not None:
            walk_nav(navMap)

    index_info = []
    for idx, sid in enumerate(spine_ids, 1):
        href, mt = manifest.get(sid, ("", ""))
        full_p = os.path.normpath(os.path.join(opf_dir, href)).replace("\\", "/")
        if full_p not in names:
            continue
        raw = z.read(full_p).decode("utf-8", errors="ignore")
        p = CleanHTMLParser()
        p.feed(raw)
        p.flush()
        text = "\n\n".join(p.lines)
        titles = toc_map.get(href, [])
        ch_title = titles[0] if titles else os.path.basename(href)
        out_txt = os.path.join(CH_DIR, f"ch_{idx:02d}.txt")
        with open(out_txt, "w", encoding="utf-8") as f:
            f.write(f"=== {ch_title} ===\n")
            if len(titles) > 1:
                f.write("小节: " + " | ".join(titles[1:]) + "\n")
            f.write("\n" + text + "\n")
        index_info.append({
            "idx": idx,
            "file": f"ch_{idx:02d}.txt",
            "href": href,
            "title": ch_title,
            "subtitles": titles[1:],
            "chars": len(text)
        })

    with open(os.path.join(OUT_ROOT, "chapters_index.json"), "w", encoding="utf-8") as f:
        json.dump(index_info, f, ensure_ascii=False, indent=2)
    print(f"EXTRACTED {len(index_info)} chapters and {img_count} images to {OUT_ROOT}")

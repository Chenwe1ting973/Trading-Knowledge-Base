"""
Scrape all 108 Chanlun lessons (body + ASCII diagrams + images + author replies)
from https://czsc108.com/lessons/001..108 using Python 3 stdlib only.
"""
import concurrent.futures
import html as html_lib
import json
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

BASE_URL = "https://czsc108.com"
KB_ROOT = r"D:\MyConfiguration\wei22.li\.gemini\antigravity\scratch\volume-price-kb"
OUT_ROOT = os.path.join(KB_ROOT, "chanlun_book")
RAW_DIR = os.path.join(OUT_ROOT, "lessons_raw")
IMG_DIR = os.path.join(OUT_ROOT, "images")
BATCH_DIR = os.path.join(OUT_ROOT, "batches")
EXT_DIR = os.path.join(OUT_ROOT, "extracted")
PLUGIN_KNOW_DIR = r"D:\MyConfiguration\wei22.li\.gemini\config\plugins\four-book-stock-copilot\knowledge"
PLUGIN_IMG_DIR = os.path.join(PLUGIN_KNOW_DIR, "chanlun_images")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

for d in (RAW_DIR, IMG_DIR, BATCH_DIR, EXT_DIR, PLUGIN_IMG_DIR):
    os.makedirs(d, exist_ok=True)


def http_get(url, retries=3, timeout=20):
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last_err = e
            time.sleep(0.8 * attempt)
    raise last_err


def clean_inline_text(s):
    s = s.replace("\u200b", "").replace("\r", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.split("\n")]
    # Collapse >1 consecutive blank lines
    out = []
    blank = False
    for ln in lines:
        if not ln:
            if not blank and out:
                out.append("")
            blank = True
        else:
            out.append(ln)
            blank = False
    while out and not out[-1]:
        out.pop()
    return "\n".join(out).strip()


class LessonParser(HTMLParser):
    def __init__(self, page_url):
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.title_parts = []
        self.in_h1 = False
        self.in_header = False
        self.skip_depth = 0  # e.g. hash-link anchors or nav buttons

        self.in_replies = False
        self.date = ""
        self.got_first_bq = False
        self.in_bq = False
        self.bq_parts = []

        self.blocks = []
        self.replies = []
        self.extra_images = []  # images appearing inside replies or appendix after #回复

        # Paragraph / heading / li buffer
        self.in_block_tag = None
        self.block_parts = []
        self.block_depth = 0

        # Pre / ASCII diagram buffer
        self.in_pre = False
        self.pre_parts = []
        self.pre_depth = 0
        self.token_line_has_br = False
        self.in_token_line = False

        # Figure / image tracking
        self.in_figure = False
        self.last_figure_img_idx = None
        self.in_figcaption = False
        self.figcaption_parts = []

        # Comment tracking
        self.in_comment = False
        self.comment_depth = 0
        self.comment_parts = []

        # Generic div depth tracker
        self.div_depth = 0

    def _flush_block(self, btype="p"):
        txt = clean_inline_text("".join(self.block_parts))
        self.block_parts = []
        if not txt:
            return
        # Skip prev/next nav labels if accidentally captured
        if txt in ("上一课", "下一课"):
            return
        self.blocks.append({"type": btype, "text": txt})

    def handle_starttag(self, tag, attrs):
        ad = dict(attrs)
        cls = ad.get("class", "")
        el_id = ad.get("id", "")

        if self.skip_depth > 0:
            self.skip_depth += 1
            return

        if tag == "a" and "hash-link" in cls:
            self.skip_depth = 1
            return

        if tag == "header":
            self.in_header = True
            return

        if tag == "h1":
            self.in_h1 = True
            return

        if tag == "h3" and el_id == "回复":
            if self.in_block_tag:
                self._flush_block()
                self.in_block_tag = None
            self.in_replies = True
            return

        if tag == "div":
            self.div_depth += 1
            if "blog-comment" in cls.split() and not self.in_comment:
                self.in_replies = True
                self.in_comment = True
                self.comment_depth = self.div_depth
                self.comment_parts = []
                return
            if self.in_pre and "token-line" in cls.split():
                self.in_token_line = True
                self.token_line_has_br = False
                return
            return

        if tag == "br":
            if self.in_comment:
                self.comment_parts.append("\n")
            elif self.in_pre:
                self.pre_parts.append("\n")
                if self.in_token_line:
                    self.token_line_has_br = True
            elif self.in_bq:
                self.bq_parts.append("\n")
            elif self.in_block_tag:
                self.block_parts.append("\n")
            return

        if tag == "img":
            src = ad.get("src", "").strip()
            if src:
                full_url = urllib.parse.urljoin(self.page_url, src)
                fname = os.path.basename(urllib.parse.urlparse(full_url).path)
                alt = ad.get("alt", "").strip()
                img_obj = {
                    "type": "img",
                    "file": fname,
                    "url": full_url,
                    "alt": alt,
                    "caption": "",
                }
                if self.in_comment:
                    self.comment_parts.append(f"\n[配图: {fname}]\n")
                    self.extra_images.append(img_obj)
                else:
                    if self.in_block_tag:
                        self._flush_block()
                        self.in_block_tag = None
                    self.blocks.append(img_obj)
                    if self.in_figure:
                        self.last_figure_img_idx = len(self.blocks) - 1
            return

        if self.in_comment:
            if tag == "p" and self.comment_parts and not self.comment_parts[-1].endswith("\n"):
                self.comment_parts.append("\n")
            return

        if tag == "figure":
            self.in_figure = True
            self.last_figure_img_idx = None
            return

        if tag == "figcaption":
            self.in_figcaption = True
            self.figcaption_parts = []
            return

        if tag == "pre" and not self.in_replies:
            if self.in_block_tag:
                self._flush_block()
                self.in_block_tag = None
            self.in_pre = True
            self.pre_parts = []
            return

        if tag == "blockquote" and not self.in_replies:
            if self.in_block_tag:
                self._flush_block()
                self.in_block_tag = None
            self.in_bq = True
            self.bq_parts = []
            return

        if not self.in_header and not self.in_pre and not self.in_bq and not self.in_comment:
            if tag in ("p", "h2", "h3", "h4", "li"):
                if self.in_block_tag and self.block_parts:
                    self._flush_block()
                self.in_block_tag = tag
                self.block_parts = []
            elif tag == "hr":
                self._flush_block()
                self.in_block_tag = None

    def handle_endtag(self, tag):
        if self.skip_depth > 0:
            self.skip_depth -= 1
            return

        if tag == "header":
            self.in_header = False
            return

        if tag == "h1":
            self.in_h1 = False
            return

        if tag == "div":
            if self.in_comment and self.div_depth == self.comment_depth:
                txt = clean_inline_text("".join(self.comment_parts))
                if txt:
                    self.replies.append(txt)
                self.in_comment = False
                self.comment_parts = []
            elif self.in_pre and self.in_token_line:
                if not self.token_line_has_br:
                    self.pre_parts.append("\n")
                self.in_token_line = False
            self.div_depth = max(0, self.div_depth - 1)
            return

        if self.in_comment:
            if tag == "p":
                self.comment_parts.append("\n")
            return

        if tag == "figcaption":
            self.in_figcaption = False
            cap = clean_inline_text("".join(self.figcaption_parts))
            if cap and self.last_figure_img_idx is not None:
                self.blocks[self.last_figure_img_idx]["caption"] = cap
            return

        if tag == "figure":
            self.in_figure = False
            self.last_figure_img_idx = None
            return

        if tag == "pre" and self.in_pre:
            self.in_pre = False
            raw_pre = "".join(self.pre_parts).replace("\r", "")
            # Trim only leading/trailing completely empty lines, preserve all spaces & full-width \u3000
            pre_lines = raw_pre.split("\n")
            while pre_lines and pre_lines[0] == "":
                pre_lines.pop(0)
            while pre_lines and pre_lines[-1] == "":
                pre_lines.pop()
            if pre_lines:
                self.blocks.append({"type": "pre", "text": "\n".join(pre_lines)})
            self.pre_parts = []
            return

        if tag == "blockquote" and self.in_bq:
            self.in_bq = False
            txt = clean_inline_text("".join(self.bq_parts))
            if not self.got_first_bq and re.match(r"^\d{4}/\d{1,2}/\d{1,2}", txt):
                self.date = txt
                self.got_first_bq = True
            elif txt:
                self.blocks.append({"type": "p", "text": txt})
            self.bq_parts = []
            return

        if tag == self.in_block_tag and not self.in_comment:
            self._flush_block("p")
            self.in_block_tag = None

    def handle_data(self, data):
        if self.skip_depth > 0:
            return
        if self.in_h1:
            self.title_parts.append(data)
            return
        if self.in_comment:
            self.comment_parts.append(data)
            return
        if self.in_figcaption:
            self.figcaption_parts.append(data)
            return
        if self.in_pre:
            self.pre_parts.append(data)
            return
        if self.in_bq:
            self.bq_parts.append(data)
            return
        if self.in_block_tag and not self.in_comment and not self.in_header:
            self.block_parts.append(data)


def parse_lesson_html(num, html_text, page_url):
    m = re.search(r'<div class="theme-doc-markdown markdown">(.*?)</article>', html_text, re.S)
    if not m:
        raise ValueError(f"Lesson {num:03d}: article body not found")
    body = m.group(1)
    # Remove pagination footer inside article if present
    body = re.split(r'<nav\s+class="pagination-nav', body, maxsplit=1)[0]

    parser = LessonParser(page_url)
    parser.feed(body)
    parser.close()

    full_title = clean_inline_text("".join(parser.title_parts))
    short_title = full_title
    if "：" in full_title:
        short_title = full_title.split("：", 1)[1].strip()
    elif ":" in full_title:
        short_title = full_title.split(":", 1)[1].strip()

    # Filter out stray bottom prev/next link blocks right before pagination
    cleaned_blocks = []
    for b in parser.blocks:
        if b["type"] == "p":
            t = b["text"].strip()
            if not t:
                continue
        cleaned_blocks.append(b)

    return {
        "num": num,
        "id": f"{num:03d}",
        "url": page_url,
        "title": full_title,
        "short_title": short_title,
        "date": parser.date,
        "blocks": cleaned_blocks,
        "replies": parser.replies,
        "reply_images": parser.extra_images,
    }


def fetch_one_lesson(num):
    url = f"{BASE_URL}/lessons/{num:03d}"
    raw_bytes = http_get(url, retries=3, timeout=20)
    html_text = raw_bytes.decode("utf-8", errors="replace")
    lesson = parse_lesson_html(num, html_text, url)
    out_path = os.path.join(RAW_DIR, f"lesson_{num:03d}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(lesson, f, ensure_ascii=False, indent=2)
    return lesson


def download_one_image(item):
    fname, url = item
    dst = os.path.join(IMG_DIR, fname)
    if os.path.exists(dst) and os.path.getsize(dst) > 100:
        return fname, True, os.path.getsize(dst)
    try:
        data = http_get(url, retries=3, timeout=25)
        with open(dst, "wb") as f:
            f.write(data)
        return fname, True, len(data)
    except Exception as e:
        return fname, False, str(e)


def write_batches(lessons):
    for b in range(9):
        start = b * 12 + 1
        end = (b + 1) * 12
        subset = [x for x in lessons if start <= x["num"] <= end]
        lines = [
            f"========== 缠中说禅《教你炒股票》批次第 {b+1:02d} 卷：第 {start:03d}–{end:03d} 课 ==========",
            "",
        ]
        for ls in subset:
            n_img = sum(1 for blk in ls["blocks"] if blk["type"] == "img")
            n_rep = len(ls["replies"])
            lines.append(f"### 【第 {ls['id']} 课】{ls['title']}")
            lines.append(f"发布时间：{ls['date']} | 配图：{n_img} 张 | 缠师回复：{n_rep} 则 | 来源：{ls['url']}")
            lines.append("")
            img_no = 0
            for blk in ls["blocks"]:
                if blk["type"] == "p":
                    lines.append(blk["text"])
                    lines.append("")
                elif blk["type"] == "pre":
                    lines.append("```text")
                    lines.append(blk["text"])
                    lines.append("```")
                    lines.append("")
                elif blk["type"] == "img":
                    img_no += 1
                    cap = f"（{blk['caption']}）" if blk.get("caption") else ""
                    lines.append(f"[配图 {img_no}: {blk['file']}{cap}]")
                    lines.append("")
            if ls["replies"]:
                lines.append(f"--- 第 {ls['id']} 课 缠师回复（共 {n_rep} 则）---")
                for ri, rep in enumerate(ls["replies"], 1):
                    lines.append(f"[回复 {ri}] {rep}")
                    lines.append("")
            lines.append("=" * 72)
            lines.append("")
        out_path = os.path.join(BATCH_DIR, f"batch_{b+1:02d}.txt")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        print(f"Wrote {out_path} ({os.path.getsize(out_path)//1024} KB, {len(subset)} lessons)")


def main():
    t0 = time.time()
    print("Fetching lessons 001..108 from https://czsc108.com ...")
    lessons = []
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(fetch_one_lesson, i): i for i in range(1, 109)}
        for fut in concurrent.futures.as_completed(futs):
            num = futs[fut]
            try:
                lessons.append(fut.result())
            except Exception as e:
                errors.append((num, str(e)))
    lessons.sort(key=lambda x: x["num"])
    if errors:
        print("LESSON ERRORS:", errors)
    assert len(lessons) == 108, f"Expected 108 lessons, got {len(lessons)}"

    total_replies = sum(len(x["replies"]) for x in lessons)
    total_img_refs = sum(
        sum(1 for b in x["blocks"] if b["type"] == "img") + len(x.get("reply_images", []))
        for x in lessons
    )
    total_pre = sum(1 for x in lessons for b in x["blocks"] if b["type"] == "pre")
    total_chars = sum(len(b["text"]) for x in lessons for b in x["blocks"] if b["type"] in ("p", "pre"))
    reply_chars = sum(len(r) for x in lessons for r in x["replies"])
    print(f"Fetched {len(lessons)} lessons in {time.time()-t0:.1f}s | body_chars={total_chars:,} | reply_chars={reply_chars:,} | replies={total_replies} | img_refs={total_img_refs} | pre_blocks={total_pre}")

    # Collect unique images across both body blocks and reply_images
    unique_imgs = {}
    for ls in lessons:
        for b in ls["blocks"]:
            if b["type"] == "img":
                unique_imgs[b["file"]] = b["url"]
        for b in ls.get("reply_images", []):
            unique_imgs[b["file"]] = b["url"]
    print(f"Downloading {len(unique_imgs)} unique .webp images ...")

    t1 = time.time()
    failed_imgs = []
    total_bytes = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for fname, ok, info in ex.map(download_one_image, sorted(unique_imgs.items())):
            if ok:
                total_bytes += info
            else:
                failed_imgs.append((fname, info))
    print(f"Images downloaded in {time.time()-t1:.1f}s | total={total_bytes/1024/1024:.2f} MB | failed={len(failed_imgs)}")
    if failed_imgs:
        print("FAILED IMGS:", failed_imgs[:20])

    # Copy images to plugin knowledge/chanlun_images/
    for fname in unique_imgs:
        src = os.path.join(IMG_DIR, fname)
        dst = os.path.join(PLUGIN_IMG_DIR, fname)
        if os.path.exists(src):
            shutil.copy2(src, dst)
    print(f"Copied {len(os.listdir(PLUGIN_IMG_DIR))} images to {PLUGIN_IMG_DIR}")

    # Save corpus JSON + JS data files
    corpus_path = os.path.join(OUT_ROOT, "chanlun_lessons_corpus.json")
    with open(corpus_path, "w", encoding="utf-8") as f:
        json.dump(lessons, f, ensure_ascii=False, indent=2)

    js_payload = "window.CHANLUN_LESSONS = " + json.dumps(lessons, ensure_ascii=False, separators=(",", ":")) + ";\n"
    for jp in (
        os.path.join(KB_ROOT, "chanlun_lessons_data.js"),
        os.path.join(PLUGIN_KNOW_DIR, "chanlun_lessons_data.js"),
    ):
        with open(jp, "w", encoding="utf-8") as f:
            f.write(js_payload)
        print(f"Wrote {jp} ({os.path.getsize(jp)/1024/1024:.2f} MB)")

    write_batches(lessons)

    # Sanity checks
    print("\n=== SANITY CHECKS ===")
    for sample_num in (1, 17, 24, 62, 81, 108):
        ls = lessons[sample_num - 1]
        imgs = sum(1 for b in ls["blocks"] if b["type"] == "img")
        pres = sum(1 for b in ls["blocks"] if b["type"] == "pre")
        print(f"  L{ls['id']}: {ls['title']} | date={ls['date']} | blocks={len(ls['blocks'])} (img={imgs}, pre={pres}) | replies={len(ls['replies'])}")

    assert total_replies >= 900, f"Too few replies: {total_replies}"
    assert total_img_refs >= 200, f"Too few image refs: {total_img_refs}"
    assert len(failed_imgs) == 0, f"Failed images: {len(failed_imgs)}"
    print("ALL SCRAPE ASSERTIONS PASSED!")


if __name__ == "__main__":
    main()

"""
QuietRadar 網站產生器

把 data/archive/ 裡每天出刊的專欄（distilled_*.json）轉成一個完整的靜態文章網站：
首頁、文章頁、分類頁、標籤頁、文章總覽、RSS、sitemap。

設計原則：
- 只依賴標準函式庫與 PyYAML，確定性輸出，同樣的資料永遠產出同樣的網站。
- 每篇文章都有圖：預設用程式繪製的封面（SVG，不涉及任何第三方圖片版權），
  若設定了圖像生成 API，則改用 AI 生成的封面（存於 data/covers/）。
- 內文一律先跳脫 HTML 再套用有限的 Markdown 語法，來源標題裡的殘留標籤不會進到頁面。

用法：
    python site_builder.py                 # 產生到 _site/
    python site_builder.py --ai-cover      # 另外替最新一篇生成 AI 封面（需 IMAGE_API_KEY）
"""
import argparse
import base64
import glob
import hashlib
import html
import json
import logging
import os
import random
import re
import shutil
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import yaml

from topic_planner import CATEGORIES, extract_title, normalize_topic, plain_text

logger = logging.getLogger("QuietRadarSite")

ARCHIVE_DIR = os.path.join("data", "archive")
COVERS_DIR = os.path.join("data", "covers")
TAIPEI = timezone(timedelta(hours=8))

DEFAULT_SITE_CONFIG: Dict[str, Any] = {
    "title": "QuietRadar",
    "tagline": "每天一篇，看懂科技產業正在發生的結構變化",
    "description": "QuietRadar 每天自動從精選來源中選題，寫成一篇有來源可查的科技商業專欄。",
    "base_url": "https://eujenz.github.io/QuietRadar",
    "author": "QuietRadar 編輯台",
    "posts_on_home": 13,
    "include_legacy": False,
}

_SUP_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_ARCHIVE_RE = re.compile(r"distilled_(\d{4}-\d{2}-\d{2})_(\d{6})\.json$")
_CITE_RE = re.compile(r"\[([⁰¹²³⁴⁵⁶⁷⁸⁹]+)\]\((https?://[^\s)]+)\)")
_LINK_RE = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_BULLET_RE = re.compile(r"^\s*[-*]\s+")


# ---------------------------------------------------------------------------
# 資料模型與載入
# ---------------------------------------------------------------------------

@dataclass
class Post:
    date: str
    title: str
    dek: str
    category: str
    tags: List[str]
    body_md: str
    sources: List[Dict[str, Any]]
    further_reading: List[Dict[str, Any]]
    generated_at: str
    briefs: List[Dict[str, Any]] = field(default_factory=list)   # 以下四項自 2.0 起才有，舊存檔為空
    radar: Dict[str, Any] = field(default_factory=dict)
    gap: List[Dict[str, Any]] = field(default_factory=list)
    coverage: Dict[str, Any] = field(default_factory=dict)
    body_html: str = ""
    sections: List[Dict[str, Any]] = field(default_factory=list)
    cite_counts: Dict[int, int] = field(default_factory=dict)
    cover: str = ""          # 相對於網站根目錄的路徑
    cover_is_ai: bool = False
    share_image: str = ""    # 社群分享用的 PNG（無法產生時退回封面）

    @property
    def path(self) -> str:
        return f"posts/{self.date}/"

    @property
    def reading_minutes(self) -> int:
        chars = len(re.sub(r"\s", "", plain_text(self.body_md)))
        return max(1, round(chars / 450))

    @property
    def display_date(self) -> str:
        y, m, d = self.date.split("-")
        return f"{y} 年 {int(m)} 月 {int(d)} 日"


def load_site_config(config_path: str = "sources.yaml") -> Dict[str, Any]:
    cfg = dict(DEFAULT_SITE_CONFIG)
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            loaded = (yaml.safe_load(f) or {}).get("site") or {}
        cfg.update({k: v for k, v in loaded.items() if v is not None})
    except FileNotFoundError:
        pass
    cfg["base_url"] = str(os.getenv("SITE_BASE_URL") or cfg["base_url"]).rstrip("/")
    return cfg


def clean_source_title(title: str) -> str:
    """清掉 RSS 帶進來的殘留 HTML、裝飾符號與整段重複的標題。"""
    t = html.unescape(str(title or ""))
    t = re.split(r"\s*<", t, maxsplit=1)[0]
    t = re.sub(r"^[^\w「『《(（\[]+", "", t).strip()
    half = len(t) // 2
    if len(t) >= 12 and len(t) % 2 == 0 and t[:half] == t[half:]:
        t = t[:half]
    m = re.match(r"^(.{6,}?)\s*\1$", t)
    if m:
        t = m.group(1)
    return t.strip() or "（無標題）"


def _fallback_title(data: Dict[str, Any]) -> str:
    signals = data.get("signals") or []
    if signals and isinstance(signals[0], dict) and signals[0].get("title"):
        return str(signals[0]["title"]).strip()
    first = re.split(r"(?<=[。？])", plain_text(data.get("overview", "")).strip())[0]
    return first[:38].rstrip("，、。") if first else ""


def load_posts(archive_dir: str = ARCHIVE_DIR, include_legacy: bool = False) -> List[Post]:
    """每個日期只取最後一版；預設只收新版專欄格式（含 citation_sources 的存檔）。"""
    latest: Dict[str, str] = {}
    for path in glob.glob(os.path.join(archive_dir, "distilled_*.json")):
        m = _ARCHIVE_RE.search(os.path.basename(path))
        if m and path > latest.get(m.group(1), ""):
            latest[m.group(1)] = path

    posts: List[Post] = []
    for date in sorted(latest, reverse=True):
        try:
            with open(latest[date], "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            logger.warning(f"略過無法解析的存檔 {latest[date]}: {e}")
            continue
        if not isinstance(data, dict):
            continue
        overview = str(data.get("overview") or "").strip()
        is_editorial = "citation_sources" in data
        if not overview or (not is_editorial and not include_legacy):
            continue

        title = extract_title(overview) or _fallback_title(data)
        if not title:
            continue
        # 移除正文開頭的大標題，網站另外渲染
        body = re.sub(r"\A\s*#\s+.+\n?", "", overview, count=1).strip() if extract_title(overview) else overview
        topic = normalize_topic(data.get("topic"), overview)

        sources = []
        for s in data.get("citation_sources") or data.get("items") or []:
            if isinstance(s, dict) and str(s.get("original_url", "")).startswith(("http://", "https://")):
                sources.append({
                    "number": int(s.get("citation_number") or len(sources) + 1),
                    "title": clean_source_title(s.get("title")),
                    "url": s["original_url"],
                    "source_name": str(s.get("source_name") or "").strip(),
                })
        further = []
        for fr in data.get("further_reading") or []:
            if isinstance(fr, dict) and str(fr.get("original_url", "")).startswith(("http://", "https://")):
                further.append({
                    "title": clean_source_title(fr.get("title")),
                    "url": fr["original_url"],
                    "source_name": str(fr.get("source_name") or "").strip(),
                    "note": str(fr.get("note") or "").strip(),
                })

        post = Post(
            date=date, title=title, dek=topic["dek"], category=topic["category"], tags=topic["tags"],
            body_md=body, sources=sources, further_reading=further,
            generated_at=str(data.get("generated_at") or f"{date}T08:00:00+08:00"),
            briefs=[b for b in data.get("briefs") or [] if isinstance(b, dict) and b.get("headline") and b.get("what")],
            radar=data.get("radar") or {}, gap=data.get("attention_gap") or [], coverage=data.get("coverage") or {},
        )
        post.body_html, post.sections, post.cite_counts = render_markdown(body, sources)
        posts.append(post)
    return posts


# ---------------------------------------------------------------------------
# Markdown → HTML（有限語法，先跳脫再套用）
# ---------------------------------------------------------------------------

def _inline(text: str, source_titles: Dict[int, str], cites: Optional[List[int]] = None) -> str:
    out = html.escape(text, quote=False)

    def cite_sub(m: "re.Match") -> str:
        n = int(m.group(1).translate(_SUP_DIGITS))
        if cites is not None:
            cites.append(n)
        tip = html.escape(source_titles.get(n, ""), quote=True)
        return f'<sup class="cite"><a href="#src-{n}" title="{tip}">{n}</a></sup>'

    out = _CITE_RE.sub(cite_sub, out)
    out = _LINK_RE.sub(
        lambda m: f'<a href="{html.escape(html.unescape(m.group(2)), quote=True)}" rel="noopener nofollow" target="_blank">{m.group(1)}</a>',
        out,
    )
    return _BOLD_RE.sub(r"<strong>\1</strong>", out)


def render_markdown(md: str, sources: List[Dict[str, Any]]) -> Tuple[str, List[Dict[str, Any]], Dict[int, int]]:
    """回傳 (HTML, 各節標題與其引用的來源編號, 每個來源被引用的次數)。"""
    titles = {s["number"]: s["title"] for s in sources}
    parts: List[str] = []
    sections: List[Dict[str, Any]] = []
    all_cites: List[int] = []
    current: Optional[Dict[str, Any]] = None

    for block in re.split(r"\n\s*\n", md.strip()):
        block = block.strip()
        if not block or re.fullmatch(r"-{3,}", block):
            continue
        cites: List[int] = []
        heading = re.match(r"^(#{1,6})\s+(.+)$", block)
        if heading and "\n" not in block:
            text = heading.group(2).strip()
            current = {"id": f"sec-{len(sections) + 1}", "title": plain_text(text), "cites": []}
            sections.append(current)
            parts.append(f'<h2 id="{current["id"]}">{_inline(text, titles)}</h2>')
            continue
        lines = block.split("\n")
        if all(_BULLET_RE.match(ln) for ln in lines):
            items = "".join("<li>" + _inline(_BULLET_RE.sub("", ln), titles, cites) + "</li>" for ln in lines)
            parts.append(f"<ul>{items}</ul>")
        elif all(ln.lstrip().startswith(">") for ln in lines):
            quote_text = " ".join(ln.lstrip()[1:].strip() for ln in lines)
            parts.append(f"<blockquote><p>{_inline(quote_text, titles, cites)}</p></blockquote>")
        else:
            parts.append(f"<p>{_inline(' '.join(ln.strip() for ln in lines), titles, cites)}</p>")
        all_cites.extend(cites)
        if current is not None:
            for n in cites:
                if n not in current["cites"]:
                    current["cites"].append(n)

    return "\n".join(parts), sections, dict(Counter(all_cites))


# ---------------------------------------------------------------------------
# 封面圖：程式繪製（預設）與 AI 生成（選用）
# ---------------------------------------------------------------------------

PALETTES: Dict[str, Tuple[str, str, str, str]] = {
    # 深底、中間色、亮色、點綴色
    "ai-business":    ("#0f2a43", "#1f6f8b", "#99d5c9", "#f2a65a"),
    "infrastructure": ("#14213d", "#33527a", "#5bc0be", "#fca311"),
    "agents":         ("#261a45", "#5b3f8c", "#b8a1e3", "#ff9f1c"),
    "platform":       ("#3a1c2a", "#8a2f5f", "#e6a4b4", "#f6c453"),
    "open-source":    ("#10312a", "#23795a", "#a7d7a0", "#f4d35e"),
    "frontier":       ("#1b1b3a", "#4a3f8f", "#9fb4ff", "#ff7d6b"),
}


def _motif(category: str, rng: random.Random, c: Tuple[str, str, str, str]) -> str:
    _, mid, light, accent = c
    out: List[str] = []
    if category == "ai-business":           # 層層堆疊的長條：價值在各層之間移動
        x = 120
        hot = rng.randrange(4, 9)
        for i in range(12):
            h = rng.randint(90, 420)
            fill = accent if i == hot else light
            op = 0.95 if i == hot else rng.uniform(0.25, 0.6)
            out.append(f'<rect x="{x}" y="{560 - h}" width="56" height="{h}" rx="6" fill="{fill}" opacity="{op:.2f}"/>')
            x += 82
    elif category == "infrastructure":      # 點陣與線路：算力與晶片
        on = {(rng.randrange(18), rng.randrange(9)) for _ in range(16)}
        for gx in range(18):
            for gy in range(9):
                px, py = 110 + gx * 58, 85 + gy * 58
                if (gx, gy) in on:
                    out.append(f'<rect x="{px - 14}" y="{py - 14}" width="28" height="28" rx="5" fill="{accent}" opacity="0.9"/>')
                else:
                    out.append(f'<circle cx="{px}" cy="{py}" r="4" fill="{light}" opacity="0.45"/>')
        for _ in range(7):
            gx, gy = rng.randrange(2, 16), rng.randrange(1, 8)
            px, py = 110 + gx * 58, 85 + gy * 58
            out.append(f'<path d="M{px} {py} h{rng.choice([-116, 116, 174])} v{rng.choice([-58, 58, 116])}" stroke="{light}" stroke-width="2.5" fill="none" opacity="0.55"/>')
    elif category == "agents":              # 節點網路：代理人彼此呼叫
        nodes = [(rng.randint(140, 1060), rng.randint(90, 540)) for _ in range(13)]
        for i, (x1, y1) in enumerate(nodes):
            near = sorted(nodes, key=lambda p: (p[0] - x1) ** 2 + (p[1] - y1) ** 2)[1:3]
            for x2, y2 in near:
                out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{light}" stroke-width="2" opacity="0.4"/>')
        for i, (x, y) in enumerate(nodes):
            r = rng.randint(10, 26)
            out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{accent if i % 5 == 0 else light}" opacity="{0.95 if i % 5 == 0 else 0.7}"/>')
    elif category == "platform":            # 同心圓與閘門：誰控制入口
        cx, cy = rng.randint(420, 780), rng.randint(260, 370)
        for i, r in enumerate(range(60, 560, 62)):
            dash = f' stroke-dasharray="{rng.randint(20, 90)} {rng.randint(12, 40)}"' if i % 2 else ""
            out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{light}" stroke-width="{3 if i % 2 else 1.5}" opacity="0.5"{dash}/>')
        out.append(f'<circle cx="{cx}" cy="{cy}" r="26" fill="{accent}"/>')
        for _ in range(5):
            r, a = rng.choice(range(122, 500, 62)), rng.uniform(0, 6.28)
            out.append(f'<circle cx="{cx + r * _cos(a):.0f}" cy="{cy + r * _sin(a):.0f}" r="9" fill="{accent}" opacity="0.9"/>')
    elif category == "open-source":         # 分支圖：開源與分叉
        ys = [150, 260, 370, 480]
        for i, y in enumerate(ys):
            out.append(f'<line x1="90" y1="{y}" x2="1110" y2="{y}" stroke="{light}" stroke-width="3" opacity="{0.6 if i == 1 else 0.3}"/>')
        for _ in range(7):
            a, b = rng.sample(range(4), 2)
            x = rng.randint(160, 940)
            out.append(f'<path d="M{x} {ys[a]} C{x + 70} {ys[a]} {x + 50} {ys[b]} {x + 120} {ys[b]}" stroke="{light}" stroke-width="3" fill="none" opacity="0.6"/>')
            out.append(f'<circle cx="{x}" cy="{ys[a]}" r="11" fill="{light}"/><circle cx="{x + 120}" cy="{ys[b]}" r="13" fill="{accent}"/>')
    else:                                   # frontier：軌道與波形
        for i in range(7):
            amp, base = rng.randint(18, 70), 120 + i * 66
            pts = " ".join(f"{x},{base + amp * _sin(x / rng.choice([70, 90, 120]) + i):.0f}" for x in range(0, 1201, 24))
            out.append(f'<polyline points="{pts}" fill="none" stroke="{accent if i == 3 else light}" stroke-width="{4 if i == 3 else 2}" opacity="{0.95 if i == 3 else 0.4}"/>')
        for _ in range(9):
            out.append(f'<circle cx="{rng.randint(60, 1140)}" cy="{rng.randint(60, 570)}" r="{rng.randint(3, 9)}" fill="{light}" opacity="0.8"/>')
    return "".join(out)


def _sin(x: float) -> float:
    import math
    return math.sin(x)


def _cos(x: float) -> float:
    import math
    return math.cos(x)


def cover_svg(seed_text: str, category: str) -> str:
    """依文章（日期＋標題）決定的抽象封面。同一篇文章永遠得到同一張圖。"""
    c = PALETTES.get(category, PALETTES["ai-business"])
    rng = random.Random(int(hashlib.sha256(seed_text.encode("utf-8")).hexdigest()[:12], 16))
    dark, mid, light, accent = c
    blobs = "".join(
        f'<circle cx="{rng.randint(0, 1200)}" cy="{rng.randint(0, 630)}" r="{rng.randint(160, 340)}" '
        f'fill="{rng.choice([mid, mid, light])}" opacity="{rng.uniform(0.18, 0.4):.2f}"/>'
        for _ in range(5)
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" preserveAspectRatio="xMidYMid slice" role="img" aria-hidden="true">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{dark}"/><stop offset="1" stop-color="{mid}"/></linearGradient>'
        '<filter id="b" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="60"/></filter></defs>'
        f'<rect width="1200" height="630" fill="url(#g)"/><g filter="url(#b)">{blobs}</g>'
        f'{_motif(category, rng, c)}</svg>'
    )


def find_ai_cover(date: str, covers_dir: str = COVERS_DIR) -> Optional[str]:
    for ext in ("webp", "png", "jpg"):
        p = os.path.join(covers_dir, f"{date}.{ext}")
        if os.path.isfile(p):
            return p
    return None


def _image_ext(data: bytes) -> Optional[str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def generate_ai_cover(post: Post, covers_dir: str = COVERS_DIR, client: Any = None) -> Optional[str]:
    """
    選用：呼叫 OpenAI 相容的圖像生成端點（POST {IMAGE_BASE_URL}/images/generations）產生封面。
    未設定 IMAGE_API_KEY 時直接略過；任何失敗都只記錄警告，網站仍使用程式繪製的封面。
    """
    api_key = os.getenv("IMAGE_API_KEY", "").strip()
    if not api_key:
        return None
    if find_ai_cover(post.date, covers_dir):
        return find_ai_cover(post.date, covers_dir)
    base_url = os.getenv("IMAGE_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("IMAGE_MODEL", "gpt-image-1")
    prompt = (
        "Editorial magazine cover illustration for a technology business column. "
        f"Theme: {CATEGORIES[post.category]['name']}. Article headline (Traditional Chinese): {post.title}. "
        "Style: modern conceptual illustration, flat shapes with subtle grain, restrained palette, wide 3:2 composition. "
        "No text, no letters, no logos, no real people, no brand marks."
    )
    try:
        import httpx
        own = client is None
        client = client or httpx.Client(timeout=180.0)
        try:
            resp = client.post(
                f"{base_url}/images/generations",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model, "prompt": prompt, "n": 1, "size": os.getenv("IMAGE_SIZE", "1536x1024")},
            )
            resp.raise_for_status()
            item = (resp.json().get("data") or [{}])[0]
            if item.get("b64_json"):
                data = base64.b64decode(item["b64_json"])
            elif str(item.get("url", "")).startswith("https://"):
                img = client.get(item["url"])
                img.raise_for_status()
                data = img.content
            else:
                raise ValueError("回應中沒有圖片")
        finally:
            if own:
                client.close()
        ext = _image_ext(data)
        if not ext:
            raise ValueError("回傳內容不是 PNG / JPEG / WebP")
        os.makedirs(covers_dir, exist_ok=True)
        path = os.path.join(covers_dir, f"{post.date}.{ext}")
        with open(path, "wb") as f:
            f.write(data)
        logger.info(f"🎨 已生成 AI 封面: {path}")
        return path
    except Exception as e:
        logger.warning(f"⚠️ AI 封面生成失敗，改用程式繪製封面: {e}")
        return None


# ---------------------------------------------------------------------------
# 樣式
# ---------------------------------------------------------------------------

CSS = """
:root{--bg:#faf8f4;--surface:#fff;--ink:#1d1c1a;--muted:#6b6862;--line:#e6e1d8;--accent:#0f766e;--accent-ink:#0b5a54;--chip:#eef4f2;--mark:#fff1c9}
@media (prefers-color-scheme:dark){:root{--bg:#131514;--surface:#1b1e1d;--ink:#ece9e3;--muted:#a09c94;--line:#2c302e;--accent:#5eead4;--accent-ink:#99f6e4;--chip:#1f2b29;--mark:#4a3d12}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 -apple-system,BlinkMacSystemFont,"PingFang TC","Noto Sans TC","Microsoft JhengHei","Segoe UI",sans-serif}
a{color:inherit;text-decoration:none}
img,svg{display:block;max-width:100%}
.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
.site-header{border-bottom:1px solid var(--line);background:var(--surface);position:sticky;top:0;z-index:5}
.site-header .wrap{display:flex;align-items:center;gap:24px;height:60px}
.brand{font-weight:800;font-size:20px;letter-spacing:.02em;display:flex;align-items:center;gap:8px;flex:none}
.brand i{width:12px;height:12px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 4px var(--chip);display:block}
.nav{display:flex;gap:4px;overflow-x:auto;scrollbar-width:none;flex:1}
.nav::-webkit-scrollbar{display:none}
.nav a{padding:6px 10px;border-radius:6px;font-size:14.5px;color:var(--muted);white-space:nowrap}
.nav a:hover,.nav a[aria-current]{color:var(--ink);background:var(--chip)}
main{padding:32px 0 64px}
.chip{display:inline-block;font-size:12.5px;font-weight:700;color:var(--accent-ink);background:var(--chip);padding:2px 10px;border-radius:999px;letter-spacing:.04em}
.meta{color:var(--muted);font-size:13.5px}
.cover{aspect-ratio:1200/630;overflow:hidden;border-radius:12px;background:var(--line)}
.cover>*{width:100%;height:100%;object-fit:cover}
.hero{display:grid;grid-template-columns:1.25fr 1fr;gap:32px;align-items:center;margin-bottom:48px}
.hero h1{font-size:clamp(26px,3.4vw,38px);line-height:1.3;margin:12px 0}
.hero p{color:var(--muted);font-size:17px;margin:0 0 14px}
.hero a:hover h1,.card a:hover h3{color:var(--accent-ink)}
.section-title{display:flex;align-items:baseline;justify-content:space-between;border-bottom:2px solid var(--ink);padding-bottom:8px;margin:0 0 24px}
.section-title h2{font-size:20px;margin:0}
.section-title a{font-size:14px;color:var(--accent-ink)}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:32px 28px}
.card h3{font-size:18px;line-height:1.45;margin:10px 0 6px}
.card p{color:var(--muted);font-size:14.5px;margin:0 0 8px;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.card .cover{margin-bottom:12px}
.cats{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:48px 0}
.cats a{border:1px solid var(--line);background:var(--surface);border-radius:10px;padding:14px 16px}
.cats a:hover{border-color:var(--accent)}
.cats b{display:block}.cats span{color:var(--muted);font-size:13.5px}
.picks{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,1fr);gap:0 36px}
.picks li{padding:14px 0;border-bottom:1px solid var(--line)}
.picks b{display:block;line-height:1.5}
.picks a:hover b{color:var(--accent-ink)}
.picks p{margin:4px 0 6px;color:var(--muted);font-size:14.5px}
.page-head{margin-bottom:32px}
.page-head h1{font-size:30px;margin:8px 0}
.page-head p{color:var(--muted);margin:0}
.list{list-style:none;margin:0;padding:0}
.list li{display:grid;grid-template-columns:150px 1fr;gap:20px;padding:18px 0;border-bottom:1px solid var(--line)}
.list h3{margin:4px 0;font-size:18px;line-height:1.45}
.list p{margin:0;color:var(--muted);font-size:14.5px}
.list a:hover h3{color:var(--accent-ink)}
.filter{width:100%;max-width:420px;padding:10px 14px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--ink);font:inherit;margin-bottom:8px}
article.post{max-width:720px;margin:0 auto}
.post header h1{font-size:clamp(28px,4.2vw,40px);line-height:1.3;margin:14px 0}
.post .dek{font-size:19px;color:var(--muted);margin:0 0 16px;line-height:1.7}
.post .cover{margin:24px 0 8px;border-radius:14px}
.post figcaption,.figure-note{color:var(--muted);font-size:13px;margin-top:6px}
.prose{font-size:18px;line-height:1.95}
.prose p{margin:0 0 1.35em}
.prose h2{font-size:23px;line-height:1.45;margin:2em 0 .8em;padding-left:14px;border-left:4px solid var(--accent)}
.prose strong{background:linear-gradient(transparent 58%,var(--mark) 58%);font-weight:700}
.prose a{color:var(--accent-ink);text-decoration:underline;text-underline-offset:3px}
.prose blockquote{margin:1.5em 0;padding:4px 20px;border-left:4px solid var(--line);color:var(--muted)}
.cite a{text-decoration:none;font-size:12px;font-weight:700;color:var(--accent-ink);background:var(--chip);border-radius:4px;padding:0 4px;margin-left:2px}
.outline{margin:28px 0 36px;padding:20px;border:1px solid var(--line);border-radius:12px;background:var(--surface)}
.outline h2{font-size:14px;letter-spacing:.08em;color:var(--muted);margin:0 0 14px;font-weight:700}
.outline ol{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.outline li{display:grid;grid-template-columns:34px 1fr;gap:12px;align-items:start;position:relative}
.outline li:not(:last-child)::after{content:"";position:absolute;left:16px;top:36px;bottom:-10px;width:2px;background:var(--line)}
.outline .n{width:34px;height:34px;border-radius:50%;background:var(--accent);color:var(--bg);font-weight:800;display:grid;place-items:center;font-size:15px}
.outline a{font-weight:700;line-height:1.5}
.outline a:hover{color:var(--accent-ink)}
.outline small{display:block;color:var(--muted);font-size:13px;margin-top:2px}
.sources,.further,.briefs,.radar{margin-top:44px;border-top:2px solid var(--ink);padding-top:16px}
.sources h2,.further h2,.briefs h2,.radar h2{font-size:18px;margin:0 0 12px}
.sources ol,.further ul,.briefs ol,.radar ul{margin:0;padding:0;list-style:none}
.sources li{display:grid;grid-template-columns:30px 1fr;gap:10px;padding:10px 0;border-bottom:1px solid var(--line);font-size:15px;scroll-margin-top:80px}
.briefs li{padding:18px 0;border-bottom:1px solid var(--line);scroll-margin-top:80px}
.briefs h3{font-size:19px;line-height:1.5;margin:0 0 8px}.briefs p{margin:0 0 8px;line-height:1.8}.briefs .meta a{text-decoration:underline;text-underline-offset:3px}
.radar li{padding:10px 0;border-bottom:1px solid var(--line)}.radar li .meta{display:block}.radar p{margin:2px 0 0}
.sources li:target{background:var(--mark)}
.sources .n{font-weight:800;color:var(--accent-ink)}
.briefs a:hover,.radar a:hover,.sources a:hover,.further a:hover{text-decoration:underline}
.further li{padding:12px 0;border-bottom:1px solid var(--line)}
.further p{margin:4px 0 0;color:var(--muted);font-size:14.5px}
.tags{display:flex;flex-wrap:wrap;gap:8px;margin:32px 0 0}
.tags a{border:1px solid var(--line);border-radius:999px;padding:3px 12px;font-size:13.5px;color:var(--muted)}
.tags a:hover{border-color:var(--accent);color:var(--accent-ink)}
.notice{margin-top:32px;padding:14px 16px;border-radius:10px;background:var(--chip);font-size:14px;color:var(--muted)}
.pager{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:40px auto 0;max-width:720px}
.pager a{border:1px solid var(--line);border-radius:10px;padding:14px 16px;background:var(--surface)}
.pager a:hover{border-color:var(--accent)}
.pager small{display:block;color:var(--muted);margin-bottom:4px}
.pager .next{text-align:right}
.related{max-width:1120px;margin:56px auto 0}
.site-footer{border-top:1px solid var(--line);padding:28px 0 40px;color:var(--muted);font-size:13.5px}
.site-footer .wrap{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap}
.site-footer a{text-decoration:underline;text-underline-offset:3px}
.about{max-width:720px;margin:0 auto}
.about h2{margin-top:1.8em}
@media (max-width:860px){.hero{grid-template-columns:1fr;gap:18px}.grid{grid-template-columns:repeat(2,1fr)}.cats{grid-template-columns:repeat(2,1fr)}}
@media (max-width:560px){.grid,.cats,.picks{grid-template-columns:1fr}.list li{grid-template-columns:1fr;gap:10px}.prose{font-size:17px}.pager{grid-template-columns:1fr}.site-header .wrap{gap:12px}}
"""

FILTER_JS = """
const q=document.getElementById('q'),items=[...document.querySelectorAll('.list li')],none=document.getElementById('none');
q.addEventListener('input',()=>{const k=q.value.trim().toLowerCase();let n=0;
items.forEach(li=>{const hit=!k||li.dataset.text.includes(k);li.hidden=!hit;if(hit)n++});none.hidden=n>0});
"""


# ---------------------------------------------------------------------------
# 頁面模板
# ---------------------------------------------------------------------------

def e(text: Any) -> str:
    return html.escape(str(text), quote=True)


def tag_slug(tag: str) -> str:
    ascii_slug = re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")
    if ascii_slug and re.fullmatch(r"[\x00-\x7f]+", tag):
        return ascii_slug
    return "t-" + hashlib.sha1(tag.encode("utf-8")).hexdigest()[:8]


def ext_link(url: Any, label: Any) -> str:
    """外部連結；網址來自外部資料，只接受 http(s)。"""
    if not str(url or "").startswith(("http://", "https://")):
        return e(label)
    return f'<a href="{e(url)}" rel="noopener nofollow" target="_blank">{e(label)}</a>'


class SiteBuilder:
    def __init__(self, posts: List[Post], config: Dict[str, Any], out_dir: str = "_site"):
        self.posts = posts
        self.cfg = config
        self.out = out_dir
        self.by_category: "OrderedDict[str, List[Post]]" = OrderedDict(
            (slug, [p for p in posts if p.category == slug]) for slug in CATEGORIES
        )
        self.by_tag: Dict[str, List[Post]] = {}
        for p in posts:
            for t in p.tags:
                self.by_tag.setdefault(t, []).append(p)

    # -- 輸出工具 --
    def write(self, rel_path: str, content: str) -> None:
        path = os.path.join(self.out, rel_path)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)

    def abs_url(self, rel_path: str) -> str:
        return f"{self.cfg['base_url']}/{quote(rel_path)}"

    # -- 共用版型 --
    def layout(self, *, root: str, path: str, title: str, description: str, body: str,
               current: str = "", og_image: str = "", og_type: str = "website", extra_head: str = "") -> str:
        site = self.cfg["title"]
        full_title = f"{title}｜{site}" if title else f"{site}｜{self.cfg['tagline']}"
        nav = [("", "首頁", "home")]
        nav += [(f"category/{s}/", CATEGORIES[s]["name"], s) for s, ps in self.by_category.items() if ps]
        if any(p.further_reading for p in self.posts):
            nav.append(("picks/", "編輯選讀", "picks"))
        nav += [("archive/", "全部文章", "archive"), ("about/", "關於", "about")]
        nav_html = "".join(
            '<a href="{}{}"{}>{}</a>'.format(root, href, ' aria-current="page"' if key == current else "", e(label))
            for href, label, key in nav
        )
        og = f'<meta property="og:image" content="{e(self.abs_url(og_image))}">' if og_image else ""
        return f"""<!DOCTYPE html>
<html lang="zh-Hant-TW">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(self.abs_url(path))}">
<meta property="og:site_name" content="{e(site)}">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{e(title or site)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(self.abs_url(path))}">
{og}
<meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/rss+xml" title="{e(site)}" href="{root}feed.xml">
<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{root}assets/style.css">
{extra_head}
</head>
<body>
<header class="site-header"><div class="wrap">
<a class="brand" href="{root}"><i></i>{e(site)}</a>
<nav class="nav" aria-label="主選單">{nav_html}</nav>
</div></header>
<main><div class="wrap">
{body}
</div></main>
<footer class="site-footer"><div class="wrap">
<span>© {datetime.now(TAIPEI).year} {e(site)} · 文章由 AI 依公開來源自動選題撰寫，事實請以文末來源為準。</span>
<span><a href="{root}feed.xml">RSS</a> · <a href="{root}about/">關於本站</a></span>
</div></footer>
</body>
</html>
"""

    def cover_tag(self, post: Post, root: str, eager: bool = False) -> str:
        loading = "eager" if eager else "lazy"
        return (f'<div class="cover"><img src="{root}{e(post.cover)}" alt="" width="1200" height="630" '
                f'loading="{loading}" decoding="async"></div>')

    def meta_line(self, post: Post) -> str:
        return f'<span class="meta"><time datetime="{post.date}">{post.display_date}</time> · 閱讀約 {post.reading_minutes} 分鐘</span>'

    def card(self, post: Post, root: str) -> str:
        return f"""<article class="card"><a href="{root}{post.path}">
{self.cover_tag(post, root)}
<span class="chip">{e(CATEGORIES[post.category]['name'])}</span>
<h3>{e(post.title)}</h3>
<p>{e(post.dek)}</p>
{self.meta_line(post)}
</a></article>"""

    def list_items(self, posts: List[Post], root: str) -> str:
        rows = []
        for p in posts:
            text = e(f"{p.title} {p.dek} {' '.join(p.tags)} {CATEGORIES[p.category]['name']}".lower())
            rows.append(f"""<li data-text="{text}">
<a href="{root}{p.path}">{self.cover_tag(p, root)}</a>
<div><span class="chip">{e(CATEGORIES[p.category]['name'])}</span>
<a href="{root}{p.path}"><h3>{e(p.title)}</h3></a>
<p>{e(p.dek)}</p>{self.meta_line(p)}</div></li>""")
        return f'<ul class="list">{"".join(rows)}</ul>'

    def picks(self) -> List[Tuple[Post, Dict[str, Any]]]:
        """各期「延伸閱讀」彙整成的選讀清單，由新到舊，同一連結只出現一次。"""
        seen, out = set(), []
        for p in self.posts:
            for fr in p.further_reading:
                if fr["url"] not in seen:
                    seen.add(fr["url"])
                    out.append((p, fr))
        return out

    def picks_html(self, picks: List[Tuple[Post, Dict[str, Any]]], root: str) -> str:
        rows = []
        for post, fr in picks:
            note = f'<p>{e(fr["note"])}</p>' if fr["note"] else ""
            rows.append(
                f'<li><a href="{e(fr["url"])}" rel="noopener nofollow" target="_blank"><b>{e(fr["title"])}</b></a>{note}'
                f'<span class="meta">{e(fr["source_name"])} · <time datetime="{post.date}">{post.display_date}</time>'
                f' · 選自〈<a href="{root}{post.path}" style="text-decoration:underline">{e(post.title)}</a>〉</span></li>')
        return f'<ul class="picks">{"".join(rows)}</ul>'

    def build_picks(self) -> None:
        picks = self.picks()
        sub = f"每天寫完專欄後，另外挑出的值得一讀的外部文章，共 {len(picks)} 則。連結皆通往原始網站。"
        body = f'''<div class="page-head"><span class="chip">編輯選讀</span><h1>編輯選讀</h1><p>{e(sub)}</p></div>
{self.picks_html(picks, "../")}'''
        self.write("picks/index.html", self.layout(
            root="../", path="picks/", title="編輯選讀", description=sub, body=body, current="picks"))

    def briefs_html(self, post: Post) -> str:
        if not post.briefs:
            return ""
        rows = []
        for n, b in enumerate(post.briefs, 1):
            links = "、".join(ext_link(s.get("url"), s.get("source_name")) for s in b.get("sources") or [])
            why = f'<p><strong>為什麼重要</strong>　{e(b["why"])}</p>' if b.get("why") else ""
            unknown = f'<p><strong>還不確定</strong>　{e(b["unknown"])}</p>' if b.get("unknown") else ""
            nums = b.get("unverified_numbers")
            check = f'<p class="meta">查核提示：{e("、".join(nums))} 未能在來源中比對到，請以原文為準。</p>' if nums else ""
            rows.append(f'<li id="brief-{n}"><h3>{e(b["headline"])}</h3><p>{e(b["what"])}</p>{why}{unknown}{check}'
                        f'<p class="meta">{e(b.get("evidence_text"))}｜來源：{links}</p></li>')
        return f'<section class="briefs"><h2>今日要聞</h2><ol>{"".join(rows)}</ol></section>'

    def radar_html(self, post: Post) -> str:
        from quietradar.newsletter import radar_change
        out = ""
        rows = post.radar.get("topics") or []
        if rows:
            ready = post.radar.get("ready")
            note = (f'與過去 {post.radar.get("baseline_days")} 次紀錄相比，依總量校正。' if ready
                    else "基準資料累積中，先列出今日聲量，還不判斷升降。")
            items = "".join(
                f'<li><b>{e(r["topic"])}</b>' + (f' <span class="chip">{e(r["state"])}</span>' if ready else "")
                + f'<span class="meta">{e(radar_change(r))}</span>'
                + (f'<p>{e(r["top"])}</p>' if r.get("top") and r.get("state") != "降溫" else "") + "</li>" for r in rows)
            out += f'<section class="radar"><h2>趨勢雷達</h2><p class="meta">{note}</p><ul>{items}</ul></section>'
        if post.gap:
            items = "".join(f'<li>{ext_link(g.get("url"), g.get("title"))}'
                            f'<span class="meta">{e("、".join(g.get("platforms") or []))}</span></li>' for g in post.gap)
            out += ('<section class="radar"><h2>熱榜溫差</h2><p class="meta">大眾正在討論、但精選來源還沒報導的話題。'
                    f'只列標題，未經查證。</p><ul>{items}</ul></section>')
        return out

    @staticmethod
    def coverage_text(post: Post) -> str:
        c = post.coverage
        if not c:
            return ""
        text = (f'本期掃描 {c.get("articles_scanned", 0)} 篇文章與 {c.get("hot_items_scanned", 0)} 則熱榜條目，'
                f'來源連線 {c.get("sources_ok", 0)}/{c.get("sources_tried", 0)}。')
        if c.get("unverified_numbers"):
            text += f'專欄中的 {"、".join(c["unverified_numbers"])} 未能在引用來源中比對到，請以原文為準。'
        return text

    # -- 各頁面 --
    def build_home(self) -> None:
        if not self.posts:
            body = '<div class="page-head"><h1>尚無文章</h1><p>第一篇專欄出刊後，這裡會自動更新。</p></div>'
            self.write("index.html", self.layout(root="", path="", title="", description=self.cfg["description"], body=body, current="home"))
            return
        lead, rest = self.posts[0], self.posts[1:int(self.cfg["posts_on_home"])]
        hero = f"""<section class="hero"><a href="{lead.path}">{self.cover_tag(lead, "", eager=True)}</a>
<a href="{lead.path}"><span class="chip">{e(CATEGORIES[lead.category]['name'])}</span>
<h1>{e(lead.title)}</h1><p>{e(lead.dek)}</p>{self.meta_line(lead)}</a></section>"""
        grid = "".join(self.card(p, "") for p in rest)
        cats = "".join(
            f'<a href="category/{s}/"><b>{e(CATEGORIES[s]["name"])}</b><span>{len(ps)} 篇 · {e(CATEGORIES[s]["desc"])}</span></a>'
            for s, ps in self.by_category.items() if ps
        )
        picks = self.picks()
        picks_block = ""
        if picks:
            picks_block = (f'<div class="section-title"><h2>編輯選讀</h2><a href="picks/">全部 {len(picks)} 則 →</a></div>'
                           f'{self.picks_html(picks[:6], "")}')
        today = ""
        if lead.briefs:
            rows = "".join(f'<li><a href="{lead.path}#brief-{n}"><b>{e(b["headline"])}</b></a>'
                           f'<span class="meta">{e(b.get("evidence_text"))}</span></li>' for n, b in enumerate(lead.briefs, 1))
            today = (f'<div class="section-title"><h2>今日要聞</h2><span class="meta">{lead.display_date}</span></div>'
                     f'<ul class="picks" style="margin-bottom:44px">{rows}</ul>')
        body = f"""{hero}
{today}
<div class="section-title"><h2>最新文章</h2><a href="archive/">全部 {len(self.posts)} 篇 →</a></div>
<div class="grid">{grid}</div>
<nav class="cats" aria-label="分類">{cats}</nav>
{picks_block}"""
        self.write("index.html", self.layout(
            root="", path="", title="", description=self.cfg["description"], body=body,
            current="home", og_image=lead.share_image))

    def build_post(self, i: int, post: Post) -> None:
        root = "../../"
        newer = self.posts[i - 1] if i > 0 else None
        older = self.posts[i + 1] if i + 1 < len(self.posts) else None
        names = {s["number"]: s["source_name"] or s["title"] for s in post.sources}

        outline = ""
        if len(post.sections) >= 2:
            rows = []
            for n, sec in enumerate(post.sections, 1):
                srcs = "、".join(dict.fromkeys(names[c] for c in sec["cites"] if c in names))
                small = f"<small>主要來源：{e(srcs)}</small>" if srcs else ""
                rows.append(f'<li><span class="n">{n}</span><div><a href="#{sec["id"]}">{e(sec["title"])}</a>{small}</div></li>')
            outline = f'<nav class="outline" aria-label="本文脈絡"><h2>本文脈絡</h2><ol>{"".join(rows)}</ol></nav>'

        sources = ""
        if post.sources:
            rows = []
            for s in post.sources:
                count = post.cite_counts.get(s["number"], 0)
                cited = f" · 文中引用 {count} 次" if count else ""
                rows.append(
                    f'<li id="src-{s["number"]}"><span class="n">{s["number"]}</span><div>'
                    f'<a href="{e(s["url"])}" rel="noopener nofollow" target="_blank">{e(s["title"])}</a>'
                    f'<div class="meta">{e(s["source_name"])}{cited}</div></div></li>')
            sources = f'<section class="sources"><h2>資料來源</h2><ol>{"".join(rows)}</ol></section>'

        further = ""
        if post.further_reading:
            rows = "".join(
                f'<li><a href="{e(fr["url"])}" rel="noopener nofollow" target="_blank"><b>{e(fr["title"])}</b></a>'
                f' <span class="meta">· {e(fr["source_name"])}</span>' + (f'<p>{e(fr["note"])}</p>' if fr["note"] else "") + "</li>"
                for fr in post.further_reading)
            further = f'<section class="further"><h2>今日其他值得一讀</h2><ul>{rows}</ul></section>'

        tags = "".join(f'<a href="{root}tag/{tag_slug(t)}/">#{e(t)}</a>' for t in post.tags)
        pager = '<nav class="pager" aria-label="上下篇">'
        pager += f'<a href="{root}{older.path}"><small>← 上一篇</small>{e(older.title)}</a>' if older else "<span></span>"
        pager += f'<a class="next" href="{root}{newer.path}"><small>下一篇 →</small>{e(newer.title)}</a>' if newer else "<span></span>"
        pager += "</nav>"

        related = [p for p in self.by_category[post.category] if p is not post][:3]
        related_html = ""
        if related:
            related_html = (f'<section class="related"><div class="section-title"><h2>更多「{e(CATEGORIES[post.category]["name"])}」</h2>'
                            f'<a href="{root}category/{post.category}/">看全部 →</a></div>'
                            f'<div class="grid">{"".join(self.card(p, root) for p in related)}</div></section>')

        caption = "封面由 AI 生成" if post.cover_is_ai else "封面為程式依文章主題繪製的示意圖"
        ld = json.dumps({
            "@context": "https://schema.org", "@type": "Article", "headline": post.title,
            "description": post.dek, "datePublished": post.generated_at, "inLanguage": "zh-Hant-TW",
            "image": self.abs_url(post.share_image), "author": {"@type": "Organization", "name": self.cfg["author"]},
            "articleSection": CATEGORIES[post.category]["name"], "keywords": post.tags,
            "mainEntityOfPage": self.abs_url(post.path),
        }, ensure_ascii=False).replace("</", "<\\/")

        body = f"""<article class="post">
<header>
<a class="chip" href="{root}category/{post.category}/">{e(CATEGORIES[post.category]['name'])}</a>
<h1>{e(post.title)}</h1>
<p class="dek">{e(post.dek)}</p>
{self.meta_line(post)}
<figure style="margin:0">{self.cover_tag(post, root, eager=True)}<figcaption>{caption}</figcaption></figure>
</header>
{outline}
<div class="prose">
{post.body_html}
</div>
<div class="tags">{tags}</div>
{sources}
{self.briefs_html(post)}
{self.radar_html(post)}
{further}
<p class="notice">{e(self.coverage_text(post))}本文由 {e(self.cfg['title'])} 自動選題、由 AI 依上列來源撰寫，未經人工逐句查證。引用的事實與數字請以原始來源為準。</p>
</article>
{pager}
{related_html}"""
        self.write(f"{post.path}index.html", self.layout(
            root=root, path=post.path, title=post.title, description=post.dek, body=body,
            current=post.category, og_image=post.share_image, og_type="article",
            extra_head=f'<script type="application/ld+json">{ld}</script>'))

    def build_listing(self, rel_dir: str, heading: str, sub: str, posts: List[Post], current: str, kicker: str) -> None:
        root = "../" * rel_dir.strip("/").count("/") + "../"
        body = f"""<div class="page-head"><span class="chip">{e(kicker)}</span><h1>{e(heading)}</h1><p>{e(sub)}</p></div>
{self.list_items(posts, root)}"""
        self.write(f"{rel_dir}index.html", self.layout(
            root=root, path=rel_dir, title=heading, description=sub, body=body, current=current,
            og_image=posts[0].share_image if posts else ""))

    def build_archive(self) -> None:
        tags = "".join(
            f'<a href="../tag/{tag_slug(t)}/">#{e(t)} <span class="meta">{len(ps)}</span></a>'
            for t, ps in sorted(self.by_tag.items(), key=lambda kv: (-len(kv[1]), kv[0])))
        body = f"""<div class="page-head"><span class="chip">文章總覽</span><h1>全部文章</h1><p>共 {len(self.posts)} 篇，每天自動更新。</p></div>
<input class="filter" id="q" type="search" placeholder="搜尋標題、導讀或標籤" aria-label="搜尋文章">
{self.list_items(self.posts, "../")}
<p id="none" class="meta" hidden>沒有符合的文章。</p>
<div class="section-title" style="margin-top:48px"><h2>標籤</h2></div>
<div class="tags" style="margin-top:0">{tags}</div>
<script>{FILTER_JS}</script>"""
        self.write("archive/index.html", self.layout(
            root="../", path="archive/", title="全部文章", description=f"{self.cfg['title']} 的全部文章與標籤。",
            body=body, current="archive"))

    def build_about(self) -> None:
        cats = "".join(f"<li><b>{e(m['name'])}</b>：{e(m['desc'])}</li>" for m in CATEGORIES.values())
        body = f"""<div class="about prose">
<h1>關於 {e(self.cfg['title'])}</h1>
<p>{e(self.cfg['description'])}</p>
<h2>這個網站怎麼運作</h2>
<p>系統一天數次安靜收集精選的 RSS、論文來源與公開熱榜，每天早上出刊一次。出刊時，程式先把不同來源對同一件事的報導合併成事件，計算有幾個獨立來源、是否也在熱榜上；再由語言模型寫出要聞與一篇專欄；最後逐一核對引用是否對得上真實來源、數字是否出現在原文中。整個流程沒有人工介入。</p>
<p>熱榜只用來了解大眾正在看什麼，不會作為專欄的事實依據。「幾個獨立來源」與升降溫都由程式計算，不是模型的判斷。熱榜收集與事件資料庫使用開源專案 <a href="https://github.com/sansan0/TrendRadar" rel="noopener" target="_blank">TrendRadar</a>。</p>
<h2>閱讀時請留意</h2>
<p>文章由 AI 撰寫，可能有理解錯誤或過度推論。每個事實後面都附有來源編號，點擊即可跳到文末的原始連結查證。封面圖為示意用途，並非新聞照片。</p>
<h2>分類</h2>
<ul>{cats}</ul>
<p><a href="../feed.xml">以 RSS 訂閱</a></p>
</div>"""
        self.write("about/index.html", self.layout(
            root="../", path="about/", title="關於", description=self.cfg["description"], body=body, current="about"))

    def build_feed(self) -> None:
        items = []
        for p in self.posts[:20]:
            try:
                pub = datetime.fromisoformat(p.generated_at)
            except ValueError:
                pub = datetime.fromisoformat(f"{p.date}T08:00:00+08:00")
            link = self.abs_url(p.path)
            items.append(
                f"<item><title>{e(p.title)}</title><link>{e(link)}</link><guid isPermaLink=\"true\">{e(link)}</guid>"
                f"<pubDate>{format_datetime(pub)}</pubDate><category>{e(CATEGORIES[p.category]['name'])}</category>"
                f"<description>{e(p.dek)}</description>"
                f"<content:encoded><![CDATA[{(p.body_html + self.briefs_html(p)).replace(']]>', ']]]]><![CDATA[>')}]]></content:encoded></item>")
        self.write("feed.xml", f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom">
<channel><title>{e(self.cfg['title'])}</title><link>{e(self.cfg['base_url'])}/</link>
<description>{e(self.cfg['description'])}</description><language>zh-TW</language>
<atom:link href="{e(self.abs_url('feed.xml'))}" rel="self" type="application/rss+xml"/>
{"".join(items)}
</channel></rss>
""")

    def build_sitemap(self, paths: List[Tuple[str, str]]) -> None:
        urls = "".join(
            f"<url><loc>{e(self.abs_url(p))}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for p, d in paths)
        self.write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
        self.write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {self.abs_url('sitemap.xml')}\n")

    def build_covers(self) -> None:
        os.makedirs(os.path.join(self.out, "assets", "covers"), exist_ok=True)
        for p in self.posts:
            ai = find_ai_cover(p.date)
            if ai:
                p.cover = f"assets/covers/{os.path.basename(ai)}"
                p.cover_is_ai = True
                shutil.copyfile(ai, os.path.join(self.out, p.cover))
            else:
                p.cover = f"assets/covers/{p.date}.svg"
                self.write(p.cover, cover_svg(f"{p.date}|{p.title}", p.category))
            p.share_image = self.build_share_card(p) or p.cover

    def build_share_card(self, post: Post) -> str:
        """社群平台不接受 SVG，另外輸出一張含標題的 PNG 分享圖；缺 Pillow 或中文字型時略過。"""
        if post.cover_is_ai:
            return ""
        try:
            from share_card import render_share_card
        except Exception:
            return ""
        rel = f"assets/cards/{post.date}.png"
        path = os.path.join(self.out, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        ok = render_share_card(
            post.title, CATEGORIES[post.category]["name"], PALETTES.get(post.category, PALETTES["ai-business"]),
            self.cfg["title"], path, date_text=post.display_date)
        return rel if ok else ""

    def build(self) -> Dict[str, int]:
        if os.path.isdir(self.out):
            shutil.rmtree(self.out)
        os.makedirs(self.out)
        self.write(".nojekyll", "")
        self.write("assets/style.css", CSS.strip() + "\n")
        self.write("assets/favicon.svg",
                   '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#0f766e"/>'
                   '<circle cx="16" cy="16" r="9" fill="none" stroke="#fff" stroke-width="2" opacity=".6"/><circle cx="16" cy="16" r="3.5" fill="#fff"/></svg>')
        self.build_covers()
        self.build_home()
        sitemap: List[Tuple[str, str]] = [("", self.posts[0].date if self.posts else ""), ("archive/", ""), ("about/", "")]
        for i, p in enumerate(self.posts):
            self.build_post(i, p)
            sitemap.append((p.path, p.date))
        for slug, ps in self.by_category.items():
            if ps:
                meta = CATEGORIES[slug]
                self.build_listing(f"category/{slug}/", meta["name"], meta["desc"], ps, slug, "分類")
                sitemap.append((f"category/{slug}/", ps[0].date))
        for tag, ps in self.by_tag.items():
            self.build_listing(f"tag/{tag_slug(tag)}/", f"#{tag}", f"標記為「{tag}」的 {len(ps)} 篇文章。", ps, "archive", "標籤")
            sitemap.append((f"tag/{tag_slug(tag)}/", ps[0].date))
        self.build_archive()
        if self.picks():
            self.build_picks()
            sitemap.append(("picks/", self.posts[0].date))
        self.build_about()
        self.build_feed()
        self.build_sitemap(sitemap)
        self.write("404.html", self.layout(
            root=f"{self.cfg['base_url']}/", path="404.html", title="找不到頁面", description="找不到頁面",
            body=f'<div class="page-head"><h1>找不到這個頁面</h1><p><a href="{self.cfg["base_url"]}/" style="text-decoration:underline">回到首頁</a></p></div>'))
        return {"posts": len(self.posts), "categories": sum(1 for ps in self.by_category.values() if ps), "tags": len(self.by_tag)}


def build_site(out_dir: str = "_site", config_path: str = "sources.yaml", archive_dir: str = ARCHIVE_DIR,
               ai_cover: bool = False) -> Dict[str, int]:
    cfg = load_site_config(config_path)
    posts = load_posts(archive_dir, include_legacy=bool(cfg.get("include_legacy")))
    if ai_cover and posts:
        generate_ai_cover(posts[0])
    return SiteBuilder(posts, cfg, out_dir).build()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="QuietRadar 網站產生器")
    parser.add_argument("--out", default="_site", help="輸出目錄（預設 _site）")
    parser.add_argument("--ai-cover", action="store_true", help="替最新一篇文章生成 AI 封面（需設定 IMAGE_API_KEY）")
    args = parser.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except Exception:
        pass
    stats = build_site(out_dir=args.out, ai_cover=args.ai_cover)
    logger.info(f"🌐 網站已產生於 {args.out}/：{stats['posts']} 篇文章、{stats['categories']} 個分類、{stats['tags']} 個標籤")


if __name__ == "__main__":
    main()

"""
原文補全：RSS 只給一兩句摘要時，抓原網頁正文。

舊版專欄的事實密度受限於 RSS 摘要；入選候選池的文章才補抓（最多一、二十篇），失敗就沿用摘要。
"""
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from typing import Any, Dict, List

import httpx

logger = logging.getLogger("QuietRadar")

MIN_SUMMARY_CHARS = 800      # 摘要已達這個長度就不補抓
MIN_BODY_CHARS = 300
MAX_BODY_CHARS = 6000
MAX_BYTES = 3_000_000
# 摘要頁或轉址頁，抓了也沒有更多內容
SKIP_HOSTS_RE = re.compile(r"^https?://(?:[\w-]+\.)*(?:arxiv\.org|github\.com|news\.ycombinator\.com|youtube\.com)(?:/|$)")

_SKIP_TAGS = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg", "figure", "button"}
_TEXT_TAGS = {"p", "h2", "h3", "li", "blockquote", "pre"}


class _BodyParser(HTMLParser):
    """收集段落文字；若頁面有 <article>，只取其中的段落。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.article = 0
        self.text_depth = 0
        self.buf: List[str] = []
        self.all: List[str] = []
        self.in_article: List[str] = []

    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf = []
        if len(text) >= 12:
            self.all.append(text)
            if self.article:
                self.in_article.append(text)

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP_TAGS:
            self.skip += 1
        elif tag == "article":
            self.article += 1
        elif tag in _TEXT_TAGS and not self.skip:
            self._flush()
            self.text_depth += 1

    def handle_endtag(self, tag):
        if tag in _SKIP_TAGS:
            self.skip = max(0, self.skip - 1)
        elif tag in _TEXT_TAGS and self.text_depth:
            self._flush()
            self.text_depth -= 1
        elif tag == "article":
            self._flush()
            self.article = max(0, self.article - 1)

    def handle_data(self, data):
        if self.text_depth and not self.skip:
            self.buf.append(data)


def extract_body(page: str) -> str:
    parser = _BodyParser()
    parser.feed(page)
    parser.close()
    parser._flush()
    inside = "\n".join(parser.in_article)
    body = inside if len(inside) >= MIN_BODY_CHARS else "\n".join(parser.all)
    return body[:MAX_BODY_CHARS]


def _fetch_body(url: str) -> str:
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) QuietRadar/2.0"}
    with httpx.Client(headers=headers, timeout=12.0, follow_redirects=True) as client:
        with client.stream("GET", url) as resp:
            if resp.status_code != 200 or "html" not in resp.headers.get("content-type", ""):
                return ""
            raw = bytearray()
            for chunk in resp.iter_bytes():
                raw += chunk
                if len(raw) > MAX_BYTES:
                    break
            encoding = resp.encoding or "utf-8"
    return extract_body(bytes(raw).decode(encoding, errors="replace"))


def enrich_articles(articles: List[Dict[str, Any]], workers: int = 6) -> int:
    """就地補全文章的 summary，回傳成功補全的篇數。"""
    todo = [a for a in articles if len(a.get("summary", "")) < MIN_SUMMARY_CHARS
            and a.get("url", "").startswith("http") and not SKIP_HOSTS_RE.match(a["url"])]

    def work(a: Dict[str, Any]) -> bool:
        try:
            body = _fetch_body(a["url"])
        except Exception as e:
            logger.debug(f"原文補全失敗 {a['url']}: {e}")
            return False
        if len(body) < MIN_BODY_CHARS or len(body) <= len(a.get("summary", "")) * 1.3:
            return False
        a["summary"] = body
        return True

    if not todo:
        return 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        done = sum(pool.map(work, todo))
    logger.info(f"📖 原文補全：{len(todo)} 篇摘要過短，成功補全 {done} 篇")
    return done

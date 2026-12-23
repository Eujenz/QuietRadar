"""
收集層：抓取訂閱來源與熱榜，寫入 TrendRadar 的每日 SQLite。

與「出刊」分離：一天可以安靜收集多次（不呼叫 LLM、不推播），出刊時再一次讀回整個時間窗。
- 熱榜抓取、排名歷史、首末出現時間：直接使用 TrendRadar（DataFetcher、LocalStorageBackend）。
- RSS：沿用 QuietRadar 既有的抓取方式（HTTP→HTTPS、Feedly 備援、Hugging Face JSON），存進同一套資料庫。
"""
import calendar
import contextlib
import hashlib
import html
import io
import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

import feedparser
import httpx

from quietradar.text import (
    TAIPEI_TZ,
    clean_feed_title,
    extract_keywords_from_list,
    get_taipei_now,
    normalize_url,
    sanitize_taiwan_terms,
)

logger = logging.getLogger("QuietRadar")

TRANSIENT_STATUS_CODES = {408, 425, 429, 500, 502, 503, 504}
FETCH_RETRY_DELAY_SECONDS = 2.0
MAX_ENTRIES_PER_SOURCE = 25
MAX_SUMMARY_CHARS = 6000
STORE_DIR = "output"

AD_TAGS = ("[推廣]", "[廣告]", "[贊助]", "[AD]", "【廣告】", "【推廣】")


# ---------------------------------------------------------------------------
# RSS 抓取
# ---------------------------------------------------------------------------

def get_with_transient_retry(client, url: str, retries: int = 1, delay: float = FETCH_RETRY_DELAY_SECONDS):
    """
    發送 GET 請求，遇到暫時性失敗（連線/逾時例外、408/425/429/5xx）時再重試 retries 次。
    404、403 等永久性錯誤不重試，直接回傳回應交由呼叫端處理。
    最後一次嘗試仍拋例外時，原樣拋出。
    """
    attempt = 0
    while True:
        try:
            resp = client.get(url)
        except Exception:
            if attempt >= retries:
                raise
        else:
            if resp.status_code not in TRANSIENT_STATUS_CODES or attempt >= retries:
                return resp
        attempt += 1
        if delay > 0:
            time.sleep(delay)


def source_id(src: Dict[str, Any]) -> str:
    """來源的穩定代號：可在 sources.yaml 指定 id，否則由網址推導（改名不影響歷史資料）。"""
    return str(src.get("id") or "rss-" + hashlib.sha1(src["url"].encode("utf-8")).hexdigest()[:10])


def html_to_text(raw: str) -> str:
    text = re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', raw or "")
    text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
    return re.sub(r'\s+', ' ', text).strip()


def _entry(title: str, link: str, summary: str, published: Optional[float]) -> Dict[str, Any]:
    return {
        "title": (title or "").strip(),
        "link": (link or "").strip(),
        "summary": html_to_text(summary)[:MAX_SUMMARY_CHARS],
        "published_ts": published,
    }


def _parse_feedly(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for it in data.get("items", []):
        link = next((a["href"] for a in it.get("alternate", []) if a.get("href")), "") or it.get("originId", "")
        summary = it.get("summary", {}).get("content", "") or it.get("content", {}).get("content", "")
        out.append(_entry(it.get("title", ""), link, summary, it["published"] / 1000.0 if it.get("published") else None))
    return out


def _parse_hf_papers(content: bytes) -> List[Dict[str, Any]]:
    data = json.loads(content)
    out = []
    for obj in data if isinstance(data, list) else []:
        paper = obj.get("paper", {})
        pid = paper.get("id", "")
        meta = f"[HF Upvotes: {paper.get('upvotes', 0)}"
        if paper.get("githubRepo"):
            meta += f" | GitHub: {paper['githubRepo']}"
        out.append(_entry(
            paper.get("title", "") or obj.get("title", ""),
            f"https://arxiv.org/abs/{pid}" if pid else "",
            meta + "]\n" + (paper.get("summary", "") or obj.get("summary", "")),
            None,
        ))
    return out


def _parse_feed(content: bytes) -> List[Dict[str, Any]]:
    out = []
    for item in feedparser.parse(content).entries:
        summary = item.get("summary", "") or item.get("description", "")
        # 有些來源（Atom、content:encoded）把全文放在 content；取較長的一份，專欄才有足夠的原文可以引用
        for block in item.get("content") or []:
            if len(block.get("value", "")) > len(summary):
                summary = block["value"]
        parsed = item.get("published_parsed") or item.get("updated_parsed")
        out.append(_entry(item.get("title", ""), item.get("link", ""), summary, calendar.timegm(parsed) if parsed else None))
    return out


def fetch_feed_entries(src: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    """抓取單一來源；全部途徑都失敗時回傳 None。"""
    name, url = src["name"], src["url"]
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) QuietRadar/2.0"}
    logger.info(f"📡 正在抓取來源: [{name}] ({url})")

    urls_to_try = [url]
    if url.startswith("http://"):
        urls_to_try.append(url.replace("http://", "https://", 1))
    content = None
    for target in urls_to_try:
        try:
            with httpx.Client(headers=headers, timeout=15.0, follow_redirects=True, verify=False) as client:
                resp = get_with_transient_retry(client, target)
            if resp.status_code == 200:
                content = resp.content
                break
            logger.warning(f"⚠️ 來源 [{name}] ({target}) 回應狀態碼異常: {resp.status_code}")
        except Exception as err:
            logger.warning(f"⚠️ 來源 [{name}] ({target}) 連線失敗: {err}")

    if not content:
        # Feedly 備援：部分網站關閉了本地 /rss，但 Feedly 雲端仍持續更新
        try:
            with httpx.Client(headers=headers, timeout=12.0) as client:
                resp = get_with_transient_retry(
                    client, f"https://cloud.feedly.com/v3/streams/contents?streamId=feed/{url}&count=25")
            if resp.status_code == 200:
                entries = _parse_feedly(resp.json())
                if entries:
                    logger.info(f"🌐 來源 [{name}] 透過 Feedly 備援取得 {len(entries)} 篇")
                    return entries
        except Exception as err:
            logger.debug(f"Feedly fallback error for {name}: {err}")
        logger.warning(f"⚠️ 來源 [{name}] 抓取失敗，跳過此來源")
        return None

    try:
        if "daily_papers" in url or "huggingface.co/api" in url:
            return _parse_hf_papers(content)
        return _parse_feed(content)
    except Exception as err:
        logger.warning(f"⚠️ 來源 [{name}] 解析失敗: {err}")
        return None


# ---------------------------------------------------------------------------
# 儲存（TrendRadar 每日 SQLite）
# ---------------------------------------------------------------------------

@dataclass
class HotItem:
    """一則熱榜條目在時間窗內的合併紀錄。"""
    title: str
    platform_id: str
    platform: str
    url: str
    ranks: List[int] = field(default_factory=list)
    count: int = 1
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None

    @property
    def best_rank(self) -> int:
        return min(self.ranks) if self.ranks else 99

    @property
    def hours(self) -> float:
        if not self.first_seen or not self.last_seen:
            return 0.0
        return (self.last_seen - self.first_seen).total_seconds() / 3600


def _at(date: str, hhmm: str) -> Optional[datetime]:
    m = re.match(r"^(\d{1,2})[-:](\d{2})", hhmm or "")
    if not m:
        return None
    d = datetime.strptime(date, "%Y-%m-%d")
    return d.replace(hour=int(m.group(1)), minute=int(m.group(2)), tzinfo=TAIPEI_TZ)


class RadarStore:
    """TrendRadar LocalStorageBackend 的薄封裝：以「最近 N 小時」而非「某一天」讀取資料。"""

    def __init__(self, data_dir: str = STORE_DIR):
        from trendradar.storage.local import LocalStorageBackend
        self.data_dir = data_dir
        self.backend = LocalStorageBackend(data_dir, enable_txt=False, enable_html=False, timezone="Asia/Taipei")

    @staticmethod
    def _quiet(func, *args):
        """TrendRadar 以 print 輸出進度；轉進 logger，維持單一日誌格式。"""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = func(*args)
        for line in buf.getvalue().splitlines():
            if line.strip():
                logger.info(line.strip())
        return result

    def _dates(self, now: datetime, hours: float) -> List[str]:
        day, out = now - timedelta(hours=hours), []
        while day.date() <= now.date():
            out.append(day.strftime("%Y-%m-%d"))
            day += timedelta(days=1)
        return out

    def save_feeds(self, results: Dict[str, Optional[List[Dict[str, Any]]]], names: Dict[str, str], now: datetime) -> None:
        from trendradar.storage.base import RSSData, RSSItem
        hhmm = now.strftime("%H-%M")
        items = {
            fid: [RSSItem(
                title=e["title"], feed_id=fid, feed_name=names[fid], url=e["link"], summary=e["summary"],
                published_at=datetime.fromtimestamp(e["published_ts"], timezone.utc).isoformat() if e["published_ts"] else "",
                crawl_time=hhmm, first_time=hhmm, last_time=hhmm,
            ) for e in entries if e["title"] and e["link"]]
            for fid, entries in results.items() if entries is not None
        }
        failed = [fid for fid, entries in results.items() if entries is None]
        self._quiet(self.backend.save_rss_data, RSSData(
            date=now.strftime("%Y-%m-%d"), crawl_time=hhmm, items=items, id_to_name=names, failed_ids=failed))

    def load_feeds(self, now: datetime, hours: float) -> Dict[str, List[Dict[str, Any]]]:
        """回傳 {來源代號: 條目}；同一網址跨日只留最新一份，並保留最早看到的時間。"""
        merged: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for date in self._dates(now, hours):
            if not self.backend._db_exists(date, "rss"):
                continue
            data = self._quiet(self.backend.get_rss_data, date)
            for fid, items in (data.items if data else {}).items():
                bucket = merged.setdefault(fid, {})
                for it in items:
                    first = _at(date, it.first_time)
                    prev = bucket.get(it.url)
                    if prev and prev["first_seen"] and (not first or prev["first_seen"] < first):
                        first = prev["first_seen"]
                    try:
                        ts = datetime.fromisoformat(it.published_at).timestamp() if it.published_at else None
                    except ValueError:
                        ts = None
                    bucket[it.url] = {"title": it.title, "link": it.url, "summary": it.summary,
                                      "published_ts": ts, "first_seen": first}
        return {fid: list(b.values()) for fid, b in merged.items()}

    def save_hotlist(self, results: Dict, names: Dict[str, str], failed: List[str], now: datetime) -> None:
        from trendradar.storage.base import convert_crawl_results_to_news_data
        data = convert_crawl_results_to_news_data(
            results, names, failed, now.strftime("%H-%M"), now.strftime("%Y-%m-%d"))
        self._quiet(self.backend.save_news_data, data)

    def load_hotlist(self, now: datetime, hours: float = 24) -> List[HotItem]:
        since = now - timedelta(hours=hours)
        merged: Dict[Tuple[str, str], HotItem] = {}
        for date in self._dates(now, hours):
            data = self._quiet(self.backend.get_today_all_data, date)
            for items in (data.items if data else {}).values():
                for it in items:
                    first, last = _at(date, it.first_time), _at(date, it.last_time)
                    if not last or last < since or last > now:
                        continue
                    key = (it.source_id, it.url or it.title)
                    ranks = [r for r in it.ranks if r]
                    if key in merged:
                        hot = merged[key]
                        hot.title, hot.last_seen = it.title, last
                        hot.ranks += ranks
                        hot.count += it.count
                    else:
                        merged[key] = HotItem(it.title, it.source_id, it.source_name, it.url, ranks, it.count,
                                              first, last)
        return list(merged.values())

    def prune(self, retention_days: int) -> None:
        self._quiet(self.backend.cleanup_old_data, retention_days)

    def close(self) -> None:
        self._quiet(self.backend.cleanup)


# ---------------------------------------------------------------------------
# 標題前置漏斗
# ---------------------------------------------------------------------------

def screen_entries(
    src: Dict[str, Any],
    entries: List[Dict[str, Any]],
    settings: Dict[str, Any],
    negative_kws: List[str],
    interest_kws: List[str],
    stats: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """標題清洗 → 無效條目與廣告 → 時效 → 排斥詞 → 關注詞計分。跨界來源不受關鍵詞漏斗限制。"""
    name = src["name"]
    filter_enabled = settings.get("title_filter_enabled", True)
    strict = settings.get("title_filter_mode", "smart") == "strict"
    max_age_days = settings.get("max_article_age_days", 7)
    is_serendipity = bool(src.get("serendipity", False))
    out = []
    for entry in entries:
        raw = re.sub(r'["\'>]+', '', re.sub(r'<[^>]+>', '', entry["title"]))
        # 指紋沿用清洗前標題（維持既有 sha256，不讓已處理文章重新入池）；顯示用標題另行清洗
        fingerprint_title = sanitize_taiwan_terms(re.sub(r'\s+', ' ', raw).strip())
        title = clean_feed_title(fingerprint_title)
        if not title or not entry["link"] or len(title) < 3 or any(tag in title for tag in AD_TAGS):
            continue
        link = normalize_url(entry["link"])
        published = entry.get("published_ts")
        if max_age_days and published and (time.time() - published) / 86400.0 > max_age_days:
            continue

        stats["total_scanned"] += 1
        relevance = 5 if is_serendipity else 0
        if filter_enabled and not is_serendipity:
            lowered = title.lower()
            hit = next((kw for kw in negative_kws if kw in lowered), None)
            if hit:
                logger.info(f"🚫 [標題漏斗攔截] 命中排斥詞「{hit}」：【{title[:35]}】")
                stats["dropped_negative"] += 1
                continue
            relevance = sum(1 for kw in interest_kws if kw in lowered)
            if strict and interest_kws and relevance == 0:
                stats["dropped_strict"] += 1
                continue

        first_seen = entry.get("first_seen")
        seen_at = datetime.fromtimestamp(published, TAIPEI_TZ) if published else first_seen
        out.append({
            "source_name": sanitize_taiwan_terms(name),
            "title": title,
            "url": link,
            "summary": entry.get("summary", ""),
            "sha256": hashlib.sha256(f"{link}|{fingerprint_title}".encode("utf-8")).hexdigest(),
            "relevance_score": relevance,
            "is_serendipity": is_serendipity,
            "seen_at": seen_at.isoformat() if seen_at else "",
        })
    return out


def fetch_sources(
    sources_config: List[Dict[str, Any]],
    profile: Optional[Dict[str, Any]] = None,
    pipeline_settings: Optional[Dict[str, Any]] = None,
    return_stats: bool = False,
    store: Optional[RadarStore] = None,
    persist: bool = True,
) -> Union[List[Dict[str, Any]], Tuple[List[Dict[str, Any]], Dict[str, Any]]]:
    """
    抓取所有來源並套用標題漏斗。

    給定 store 時，會先把本次結果寫入每日資料庫（persist=True），再併入時間窗內先前收集到的條目，
    所以兩次出刊之間曾出現、但現在已被擠出 RSS 的文章也不會漏掉；當下連線失敗的來源則改用已收集的資料。
    """
    settings = pipeline_settings or {}
    prof = profile or {}
    filter_enabled = settings.get("title_filter_enabled", True)
    negative_kws = extract_keywords_from_list(prof.get("negative_topics", [])) if filter_enabled else []
    interest_kws = extract_keywords_from_list(prof.get("interests", [])) if filter_enabled else []
    stats: Dict[str, Any] = {"sources_tried": 0, "successful_sources": 0, "failed_sources": [], "total_scanned": 0,
                             "dropped_negative": 0, "dropped_strict": 0, "accepted_count": 0, "stored_entries": 0}

    enabled = [s for s in sources_config if s.get("enabled", True)]
    names = {source_id(s): s["name"] for s in enabled}
    live: Dict[str, Optional[List[Dict[str, Any]]]] = {}
    for src in enabled:
        stats["sources_tried"] += 1
        entries = fetch_feed_entries(src)
        live[source_id(src)] = entries[:MAX_ENTRIES_PER_SOURCE] if entries is not None else None
        if entries is None:
            stats["failed_sources"].append(src["name"])
        else:
            stats["successful_sources"] += 1

    now = get_taipei_now()
    stored: Dict[str, List[Dict[str, Any]]] = {}
    if store:
        try:
            if persist:
                store.save_feeds(live, names, now)
            stored = store.load_feeds(now, hours=float(settings.get("collect_window_hours", 48)))
        except Exception as err:
            logger.warning(f"⚠️ 收集資料庫讀寫失敗，本期只使用即時抓取結果: {err}")

    articles: List[Dict[str, Any]] = []
    for src in enabled:
        fid = source_id(src)
        merged = {e["link"]: e for e in stored.get(fid, [])}
        for e in live[fid] or []:
            merged[e["link"]] = {**e, "first_seen": merged.get(e["link"], {}).get("first_seen") or now}
        stats["stored_entries"] += len(stored.get(fid, []))
        articles.extend(screen_entries(src, list(merged.values()), settings, negative_kws, interest_kws, stats))

    if settings.get("title_filter_mode", "smart") == "smart":
        articles.sort(key=lambda a: a["relevance_score"], reverse=True)
    stats["accepted_count"] = len(articles)
    logger.info(f"🌪️ 標題前置漏斗：掃描 {stats['total_scanned']} 則，排斥詞攔截 {stats['dropped_negative']} 篇，"
                f"嚴格過濾 {stats['dropped_strict']} 篇，放行 {len(articles)} 篇")
    return (articles, stats) if return_stats else articles


# ---------------------------------------------------------------------------
# 熱榜（TrendRadar / newsnow）
# ---------------------------------------------------------------------------

def fetch_hotlist(config: Dict[str, Any], store: RadarStore) -> Dict[str, Any]:
    """用 TrendRadar 的 DataFetcher 抓熱榜並存檔。熱榜只作為熱度佐證，不會成為專欄的事實來源。"""
    from trendradar.crawler.fetcher import DataFetcher
    platforms = [p for p in config.get("platforms", []) if p.get("enabled", True)]
    if not config.get("enabled", True) or not platforms:
        return {"tried": 0, "ok": 0, "failed": []}
    fetcher = DataFetcher(api_url=config.get("api_url") or None)
    results, names, failed = store._quiet(
        fetcher.crawl_websites,
        [(p["id"], p["name"]) for p in platforms],
        int(config.get("request_interval_ms", 1000)),
        {p["id"]: p["expected_domain"] for p in platforms if p.get("expected_domain")},
    )
    store.save_hotlist(results, names, failed, get_taipei_now())
    return {"tried": len(platforms), "ok": len(results), "failed": [names.get(f, f) for f in failed]}


def collect(config: Dict[str, Any], store: Optional[RadarStore] = None) -> Dict[str, Any]:
    """只收集、不出刊：供排程一天執行數次，累積熱榜時間序列與 RSS 條目。"""
    store = store or RadarStore()
    settings = config.get("pipeline_settings", {})
    _, stats = fetch_sources(config.get("sources", []), config.get("profile", {}), settings,
                             return_stats=True, store=store)
    try:
        stats["hotlist"] = fetch_hotlist(config.get("hotlist", {}), store)
    except Exception as err:
        logger.warning(f"⚠️ 熱榜抓取失敗（不影響 RSS）: {err}")
        stats["hotlist"] = {"tried": 0, "ok": 0, "failed": []}
    store.prune(int(settings.get("store_retention_days", 14)))
    return stats

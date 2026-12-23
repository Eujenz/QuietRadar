"""
趨勢層：主題升降溫、事件追蹤天數、熱榜溫差。全部是可重算的數字，不經過 LLM。

每日快照存成 data/trends/YYYY-MM-DD.json 並進版控，因此基準線不會因為 GitHub Actions 快取失效而消失。
"""
import json
import logging
import os
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from quietradar.stories import Story, TitleMatcher, tokenize
from quietradar.text import sanitize_taiwan_terms, to_taiwan_traditional

logger = logging.getLogger("QuietRadar")

TRENDS_DIR = os.path.join("data", "trends")
TOPICS_FILE = os.path.join("config", "topics.txt")
BASELINE_DAYS = 7
MIN_BASELINE_DAYS = 3
STORY_GAP_DAYS = 3
_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")


class TopicBook:
    """追蹤主題；語法與比對規則直接使用 TrendRadar 的 frequency_words。"""

    def __init__(self, path: str = TOPICS_FILE):
        from trendradar.core.frequency import _word_matches, load_frequency_words, matches_word_groups
        self._match, self._word_matches = matches_word_groups, _word_matches
        try:
            self.groups, self.excludes, self.global_filters = load_frequency_words(path)
        except FileNotFoundError:
            logger.warning(f"⚠️ 找不到主題設定 {path}，本期不計算趨勢")
            self.groups, self.excludes, self.global_filters = [], [], []

    def topics_of(self, titles: List[str]) -> List[str]:
        """一個事件的所有標題一起判斷；任一標題命中全域排除（例如演唱會）就不算追蹤主題。"""
        texts = [to_taiwan_traditional(t).lower() for t in titles]
        if any(self._word_matches(f, t) for t in texts for f in self.global_filters):
            return []
        return [g["display_name"] or g["group_key"] for g in self.groups
                if any(self._match(t, [g], self.excludes) for t in texts)]


def load_snapshots(now: datetime, days: int = 30, trends_dir: str = TRENDS_DIR) -> List[Dict[str, Any]]:
    """讀取今天以前的每日快照，由舊到新。"""
    if not os.path.isdir(trends_dir):
        return []
    today, since = now.strftime("%Y-%m-%d"), (now - timedelta(days=days)).strftime("%Y-%m-%d")
    out = []
    for name in sorted(os.listdir(trends_dir)):
        m = _DATE_RE.match(name)
        if not m or not since <= m.group(1) < today:
            continue
        try:
            with open(os.path.join(trends_dir, name), "r", encoding="utf-8") as f:
                out.append(json.load(f))
        except Exception as e:
            logger.warning(f"⚠️ 略過無法解析的趨勢快照 {name}: {e}")
    return out


def tag_stories(stories: List[Story], book: TopicBook, snapshots: List[Dict[str, Any]], matcher: TitleMatcher,
                now: datetime) -> None:
    """標上主題與連續追蹤天數（與過去快照的事件標題比對，中斷超過 3 天就重新起算）。"""
    past = [(s["date"], tokenize(st["title"])) for s in snapshots for st in s.get("stories", [])]
    for story in stories:
        titles = [a["title"] for a in story.articles] or [h.title for h in story.hot]
        story.topics = book.topics_of(titles)
        if not past or not story.articles:
            continue
        token_sets = [tokenize(t) for t in titles]
        dates = sorted({d for d, toks in past if any(matcher.same_event(toks, ts) for ts in token_sets)}, reverse=True)
        cursor, streak = now.date(), 0
        for d in dates:
            day = datetime.strptime(d, "%Y-%m-%d").date()
            if (cursor - day).days > STORY_GAP_DAYS:
                break
            cursor, streak = day, streak + 1
        story.days_tracked = streak + 1


def count_topics(stories: List[Story], now: datetime, hours: float = 24) -> Dict[str, Dict[str, Any]]:
    """
    近 24 小時各主題的聲量。以「事件 × 來源／平台」計數：同一來源重複報導同一件事只算一次，
    避免單一網站洗版被誤認為趨勢。
    """
    out: Dict[str, Dict[str, Any]] = {}
    for s in stories:
        recent = {a["source_name"] for a in s.articles if a.get("seen_at")
                  and now - datetime.fromisoformat(a["seen_at"]) <= timedelta(hours=hours)}
        volume = len(recent) + len(s.platforms)
        if not volume:
            continue
        for topic in s.topics:
            row = out.setdefault(topic, {"count": 0, "events": 0, "top": "", "_best": -1.0})
            row["count"] += volume
            row["events"] += 1
            if s.score > row["_best"]:
                row["_best"], row["top"] = s.score, sanitize_taiwan_terms(s.title)
    for row in out.values():
        row.pop("_best")
    return out


def total_volume(stories: List[Story], now: datetime, hours: float = 24) -> int:
    total = 0
    for s in stories:
        total += len(s.platforms) + len({a["source_name"] for a in s.articles if a.get("seen_at")
                                         and now - datetime.fromisoformat(a["seen_at"]) <= timedelta(hours=hours)})
    return total


def build_radar(counts: Dict[str, Dict[str, Any]], total: int, snapshots: List[Dict[str, Any]],
                limit: int = 6) -> Dict[str, Any]:
    """
    與過去 7 份快照的平均比較。用「占總量比例」而非絕對則數，某天有來源掛掉時不會誤判為降溫。
    基準不足 3 天時只列聲量，不宣稱升降。
    """
    base = [s for s in snapshots if s.get("total")][-BASELINE_DAYS:]
    ready = len(base) >= MIN_BASELINE_DAYS
    rows = []
    for topic in set(counts) | {t for s in base for t in s.get("topics", {})}:
        now_row = counts.get(topic, {"count": 0, "events": 0, "top": ""})
        history = [s.get("topics", {}).get(topic, {}).get("count", 0) for s in base]
        row = {"topic": topic, **now_row, "history": history, "baseline": None, "ratio": None, "state": "累積中"}
        if ready and total:
            share = sum(h / s["total"] for h, s in zip(history, base)) / len(base)
            expected = share * total
            row["baseline"] = round(expected, 1)
            if not any(history):
                row["state"] = "新出現" if now_row["count"] >= 2 else "零星"
            else:
                # 加 1 平滑：1 則變 3 則不該被說成暴增三倍
                row["ratio"] = round((now_row["count"] + 1) / (expected + 1), 2)
                if row["ratio"] >= 1.5 and now_row["count"] >= 3:
                    row["state"] = "升溫"
                elif row["ratio"] <= 0.6 and expected >= 3:
                    row["state"] = "降溫"
                else:
                    row["state"] = "持平"
        rows.append(row)
    if ready:
        order = {"升溫": 0, "新出現": 1, "降溫": 2, "持平": 3, "零星": 4}
        rows.sort(key=lambda r: (order[r["state"]], -abs((r["ratio"] or 1) - 1), -r["count"], r["topic"]))
        moving = [r for r in rows if order[r["state"]] <= 2]
        rows = (moving + sorted((r for r in rows if r["state"] == "持平"), key=lambda r: -r["count"]))[:limit]
    else:
        rows = sorted((r for r in rows if r["count"]), key=lambda r: (-r["count"], r["topic"]))[:limit]
    return {"baseline_days": len(base), "ready": ready, "topics": rows}


def attention_gap(stories: List[Story], limit: int = 3) -> List[Dict[str, Any]]:
    """熱榜溫差：大眾正在看、也落在追蹤主題內，但精選來源還沒有報導的話題。只列標題，不寫成事實。"""
    gap = [s for s in stories if s.hot and not s.articles and s.topics and (len(s.platforms) >= 2 or s.heat() >= 70)]
    gap.sort(key=lambda s: (-len(s.platforms), -s.heat()))
    return [{
        "title": sanitize_taiwan_terms(s.title),
        "url": next((h.url for h in s.hot if h.url), ""),
        "platforms": s.platforms,
        "topics": s.topics,
    } for s in gap[:limit]]


def save_snapshot(now: datetime, counts: Dict[str, Dict[str, Any]], total: int, stories: List[Story],
                  trends_dir: str = TRENDS_DIR, keep: int = 15) -> str:
    """寫入今日快照；同日重跑會覆蓋。"""
    top = sorted((s for s in stories if s.articles), key=lambda s: -s.score)[:keep]
    data = {
        "date": now.strftime("%Y-%m-%d"),
        "generated_at": now.isoformat(timespec="seconds"),
        "total": total,
        "topics": dict(sorted(counts.items(), key=lambda kv: -kv[1]["count"])),
        "stories": [{"title": s.title, "sources": s.sources, "platforms": s.platforms, "days_tracked": s.days_tracked}
                    for s in top],
    }
    os.makedirs(trends_dir, exist_ok=True)
    path = os.path.join(trends_dir, f"{data['date']}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


def analyze(articles: List[Dict[str, Any]], hot_items: List[Any], now: datetime, topics_file: str = TOPICS_FILE,
            trends_dir: Optional[str] = None) -> Dict[str, Any]:
    """事件聚合 → 標主題與追蹤天數 → 評分 → 趨勢雷達與熱榜溫差。"""
    from quietradar.stories import build_stories, score_stories
    matcher = TitleMatcher([a["title"] for a in articles] + [h.title for h in hot_items])
    stories = build_stories(articles, hot_items, matcher)
    snapshots = load_snapshots(now, trends_dir=trends_dir or TRENDS_DIR)
    tag_stories(stories, TopicBook(topics_file), snapshots, matcher, now)
    score_stories(stories, now)
    counts, total = count_topics(stories, now), total_volume(stories, now)
    return {"stories": stories, "counts": counts, "total": total,
            "radar": build_radar(counts, total, snapshots), "gap": attention_gap(stories)}

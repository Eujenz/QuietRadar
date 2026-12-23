"""
事件層：把多個來源對同一件事的報導合併成「事件」，並用程式算出佐證強度。

舊版直接把 15 篇互不相關的摘要丟給模型，模型只能硬找共通點，於是每天都寫成同一個論點。
這一層先回答三個問題，再交給模型寫作：哪些文章在講同一件事、有幾個獨立來源、大眾有沒有在看。
全部是確定性計算，不呼叫 LLM。
"""
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Set

from quietradar.collector import HotItem
from quietradar.text import to_taiwan_traditional

# 太常見、不足以證明「兩個標題在講同一件事」的詞
GENERIC_TOKENS = {
    "the", "and", "for", "with", "from", "your", "you", "how", "why", "what", "new", "now", "show", "hn", "ainews",
    "ai", "llm", "llms", "agent", "agents", "model", "models", "app", "api", "ceo", "open", "source", "data", "code",
    "openai", "anthropic", "google", "meta", "microsoft", "apple", "nvidia", "claude", "chatgpt", "gemini", "gpt",
    "using", "are", "is", "of", "to", "in", "on", "an", "at", "by", "it", "its", "as", "or", "via", "our", "can",
}
LINK_OVERLAP = 0.5
LINK_COSINE = 0.34
MIN_SHARED = 3

_LATIN_RE = re.compile(r"[a-z][a-z0-9]*(?:[.+\-][a-z0-9]+)*|\d+(?:[.,]\d+)*%?")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(title: str) -> Set[str]:
    """英數詞保留整詞，中文取相鄰二字；先轉繁體，簡繁標題才比得起來。"""
    text = to_taiwan_traditional(title or "").lower()
    tokens = {t for t in _LATIN_RE.findall(text) if len(t) >= 2}
    for run in _CJK_RE.findall(text):
        tokens.update(run[i:i + 2] for i in range(len(run) - 1))
    return tokens


class TitleMatcher:
    """以整個語料的 IDF 加權比對標題：罕見詞重疊才算數。"""

    def __init__(self, titles: Iterable[str]):
        self.df: Counter = Counter()
        self.n = 0
        for t in titles:
            self.n += 1
            self.df.update(tokenize(t))

    def weight(self, token: str) -> float:
        base = math.log((self.n + 1) / (self.df.get(token, 0) + 1)) + 1
        return base * (0.35 if token in GENERIC_TOKENS else 1.0)

    def same_event(self, a: Set[str], b: Set[str]) -> float:
        """回傳相似度；0 代表不是同一件事。"""
        shared = a & b
        if not shared:
            return 0.0
        distinctive = shared - GENERIC_TOKENS
        w_shared = sum(self.weight(t) for t in shared)
        w_a, w_b = sum(self.weight(t) for t in a), sum(self.weight(t) for t in b)
        cosine = w_shared / math.sqrt(w_a * w_b)
        if len(distinctive) >= MIN_SHARED and w_shared / min(w_a, w_b) >= LINK_OVERLAP and cosine >= LINK_COSINE:
            return cosine
        # 中英文標題共用的產品名或版號（例如 gpt-6.2 + astra）：至少兩個罕見英數詞
        rare = [t for t in distinctive if t[0].isascii() and t[0].isalpha() and len(t) >= 4
                and self.df.get(t, 0) <= max(6, self.n * 0.01)]
        if len(rare) >= 2:
            return max(cosine, 0.35)
        return 0.0


@dataclass
class Story:
    """一個事件：一至多篇精選來源文章，加上熱榜上的對應條目。"""
    articles: List[Dict[str, Any]] = field(default_factory=list)
    hot: List[HotItem] = field(default_factory=list)
    selected: List[Dict[str, Any]] = field(default_factory=list)  # 實際送進模型的篇章（articles 的子集）
    topics: List[str] = field(default_factory=list)
    days_tracked: int = 1
    score: float = 0.0
    story_id: str = ""

    @property
    def title(self) -> str:
        return self.articles[0]["title"] if self.articles else to_taiwan_traditional(self.hot[0].title)

    @property
    def sources(self) -> List[str]:
        return list(dict.fromkeys(a["source_name"] for a in self.articles))

    @property
    def platforms(self) -> List[str]:
        return list(dict.fromkeys(to_taiwan_traditional(h.platform) for h in self.hot))

    @property
    def is_serendipity(self) -> bool:
        return bool(self.articles) and all(a.get("is_serendipity") for a in self.articles)

    def heat(self) -> float:
        """0～100 的熱度：直接使用 TrendRadar 的排名／頻次／高位占比加權。"""
        from trendradar.core.analyzer import calculate_news_weight
        weights = {"RANK_WEIGHT": 0.6, "FREQUENCY_WEIGHT": 0.3, "HOTNESS_WEIGHT": 0.1}
        return max((calculate_news_weight({"ranks": h.ranks, "count": h.count}, 5, weights) for h in self.hot),
                   default=0.0)

    def evidence(self) -> Dict[str, Any]:
        """佐證強度：全部由程式計算，模型不能更動。"""
        return {
            "sources": self.sources,
            "source_count": len(self.sources),
            "platforms": self.platforms,
            "best_rank": min((h.best_rank for h in self.hot), default=None),
            "hours_on_list": round(max((h.hours for h in self.hot), default=0.0)),
            "days_tracked": self.days_tracked,
            "topics": self.topics,
        }


def evidence_line(ev: Dict[str, Any]) -> str:
    """把佐證強度寫成一行人看得懂的字。"""
    n = ev.get("source_count", 0)
    parts = [f"{n} 個獨立來源" if n > 1 else "單一來源，尚無交叉佐證"]
    if ev.get("platforms"):
        hot = f"同時在{'、'.join(ev['platforms'][:3])}{'等 ' + str(len(ev['platforms'])) + ' 個' if len(ev['platforms']) > 3 else ''}熱榜"
        if ev.get("best_rank") and ev["best_rank"] < 99:
            hot += f"，最高第 {ev['best_rank']} 名"
        if ev.get("hours_on_list", 0) >= 2:
            hot += f"，在榜約 {ev['hours_on_list']} 小時"
        parts.append(hot)
    if ev.get("days_tracked", 1) > 1:
        parts.append(f"第 {ev['days_tracked']} 天追蹤")
    return " · ".join(parts)


def build_stories(articles: List[Dict[str, Any]], hot_items: List[HotItem],
                  matcher: Optional[TitleMatcher] = None) -> List[Story]:
    """
    星狀聚合：以連結數最多的標題為中心，只收與中心直接相似的標題。
    不做遞移合併，避免 A≈B、B≈C 把不相干的 A 與 C 併在一起。
    """
    nodes: List[Any] = list(articles) + list(hot_items)
    titles = [n["title"] if isinstance(n, dict) else n.title for n in nodes]
    matcher = matcher or TitleMatcher(titles)
    tokens = [tokenize(t) for t in titles]

    index: Dict[str, List[int]] = defaultdict(list)
    for i, toks in enumerate(tokens):
        for t in toks:
            index[t].append(i)
    links: Dict[int, Dict[int, float]] = defaultdict(dict)
    for i, toks in enumerate(tokens):
        shared: Counter = Counter()
        for t in toks:
            if t not in GENERIC_TOKENS:
                shared.update(j for j in index[t] if j > i)
        for j, n in shared.items():
            if n >= 2:
                sim = matcher.same_event(toks, tokens[j])
                if sim:
                    links[i][j] = links[j][i] = sim

    n_articles = len(articles)
    order = sorted(range(len(nodes)), key=lambda i: (i >= n_articles, -len(links[i]), i))
    taken: Set[int] = set()
    stories: List[Story] = []
    for i in order:
        if i in taken:
            continue
        members = [i] + sorted((j for j in links[i] if j not in taken), key=lambda j: -links[i][j])
        taken.update(members)
        stories.append(Story(
            articles=[nodes[j] for j in members if j < n_articles],
            hot=[nodes[j] for j in members if j >= n_articles],
        ))
    return stories


def score_stories(stories: List[Story], now: datetime) -> None:
    """
    排序分數。精選來源的交叉佐證權重最高，熱榜只加分、不能單獨讓一則事件入選
    （維持「來源優先、熱榜為輔」的原則）。
    """
    for s in stories:
        fresh = 0.0
        for a in s.articles:
            if a.get("seen_at"):
                age_h = (now - datetime.fromisoformat(a["seen_at"])).total_seconds() / 3600
                fresh = max(fresh, 2.0 * max(0.0, 1 - age_h / 72))
        relevance = max((a.get("relevance_score", 0) for a in s.articles if not a.get("is_serendipity")), default=0)
        s.score = round(
            3.0 * (min(len(s.sources), 4) - 1)
            + 1.0 * min(len(s.platforms), 4)
            + s.heat() / 40
            + 1.0 * min(len(s.topics), 3)
            + 0.5 * min(relevance, 3)
            + fresh, 3)


def assemble_pool(stories: List[Story], max_articles: int, serendipity_quota: int,
                  per_story: int = 4, per_source: int = 3) -> List[Story]:
    """
    槓鈴候選池：依分數挑事件，保障跨界名額，並限制單一來源篇數。

    標記 processed 的文章（前幾期用過）仍計入佐證，但不再送進模型；唯一例外是跨界來源更新較慢，
    新文章不足名額時可重用。回傳入選事件（已編 T01…），要送進模型的篇章放在 selected。
    """
    used: Counter = Counter()
    picked: List[Story] = []

    def take(candidates: List[Story], budget: int, cap: int, reuse: bool = False) -> int:
        spent = 0
        for s in candidates:
            if spent >= budget:
                break
            if any(s is p for p in picked):
                continue
            chosen: List[Dict[str, Any]] = []
            # 同一事件每個來源只收內容最完整的一篇
            by_source = Counter()
            for a in sorted(s.articles, key=lambda a: -len(a.get("summary", ""))):
                if len(chosen) >= min(per_story, budget - spent):
                    break
                if a.get("processed") and not reuse:
                    continue
                if by_source[a["source_name"]] or used[a["source_name"]] >= cap:
                    continue
                by_source[a["source_name"]] += 1
                chosen.append(a)
            if not chosen:
                continue
            used.update(a["source_name"] for a in chosen)
            spent += len(chosen)
            s.selected = chosen
            picked.append(s)
        return spent

    ranked = sorted((s for s in stories if s.articles), key=lambda s: -s.score)
    core = [s for s in ranked if not s.is_serendipity]
    cross = [s for s in ranked if s.is_serendipity]
    quota = min(serendipity_quota, max_articles)
    spent = take(cross, quota, per_source)
    if spent < quota:
        spent += take(cross, quota - spent, per_source, reuse=True)
    spent += take(core, max_articles - spent, per_source)
    if spent < max_articles:  # 任一方不足時由另一方補滿
        spent += take(cross, max_articles - spent, per_source)
    if spent < max_articles:  # 來源太少時才放寬單一來源上限
        take(ranked, max_articles - spent, max_articles)
    picked.sort(key=lambda s: -s.score)
    for i, s in enumerate(picked, 1):
        s.story_id = f"T{i:02d}"
    return picked

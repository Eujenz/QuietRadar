"""事件聚合、趨勢、原文補全、審稿查核與新版面的單元測試。"""
import json
import os
from datetime import datetime, timedelta

import pytest

from quietradar.briefs import build_briefs, story_briefing
from quietradar.collector import HotItem, RadarStore
from quietradar.enrich import extract_body
from quietradar.factcheck import check_overview_numbers, review_draft, revision_request, title_objections, unsupported_numbers
from quietradar.newsletter import format_newsletter_markdown
from quietradar.stories import Story, assemble_pool, build_stories, evidence_line
from quietradar.text import TAIPEI_TZ
from quietradar.trends import TopicBook, analyze, build_radar, save_snapshot
from site_builder import SiteBuilder, load_posts, load_site_config

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOPICS = os.path.join(ROOT, "config", "topics.txt")
NOW = datetime(2026, 12, 23, 7, 30, tzinfo=TAIPEI_TZ)


def art(title, source, url=None, **kw):
    return {"title": title, "source_name": source, "url": url or f"https://x.test/{source}/{title}", "summary": "內文" * 50,
            "sha256": title + source, "seen_at": NOW.isoformat(), "relevance_score": 0, **kw}


# --- 事件聚合 ---

def test_same_event_merges_across_sources_and_scripts():
    stories = build_stories(
        [art("輝達宣布收購以色列晶片新創 Deci", "甲"), art("輝達收購以色列晶片新創 Deci，金額未公開", "乙"), art("蘋果推出新款智慧眼鏡", "甲")],
        [HotItem("英伟达收购以色列芯片初创 Deci", "zhihu", "知乎", "", [2])])
    top = max(stories, key=lambda s: len(s.articles))
    assert top.sources == ["甲", "乙"] and top.platforms == ["知乎"]
    assert len(stories) == 2


def test_shared_company_name_alone_is_not_same_event():
    stories = build_stories([art("OpenAI 推出新的影片模型", "甲"), art("OpenAI 遭前員工提告", "乙")], [])
    assert len(stories) == 2


def test_pool_keeps_serendipity_quota_and_source_cap():
    core = [Story(articles=[art(f"核心{i}", "霸版來源")], score=10 - i) for i in range(8)]
    core += [Story(articles=[art(f"其他{i}", f"來源{i}")], score=1) for i in range(6)]
    cross = [Story(articles=[art(f"跨界{i}", f"跨界{i}", is_serendipity=True)], score=0) for i in range(4)]
    picked = assemble_pool(core + cross, max_articles=10, serendipity_quota=3)
    chosen = [a for s in picked for a in s.selected]
    assert len(chosen) == 10
    assert sum(bool(a.get("is_serendipity")) for a in chosen) >= 3
    assert sum(a["source_name"] == "霸版來源" for a in chosen) == 3


def test_processed_article_counts_as_evidence_but_is_not_resent():
    s = Story(articles=[art("舊報導", "甲", processed=True), art("新報導", "乙")], score=1)
    assemble_pool([s], 5, 0)
    assert [a["title"] for a in s.selected] == ["新報導"]
    assert s.evidence()["source_count"] == 2


def test_evidence_line_does_not_overclaim_single_source():
    assert "單一來源，尚無交叉佐證" in evidence_line({"source_count": 1})


# --- 趨勢 ---

def snap(i, count, total=100):
    return {"date": f"2026-12-{i:02d}", "total": total, "topics": {"晶片": {"count": count}}}


def test_radar_needs_three_days_before_claiming_direction():
    counts = {"晶片": {"count": 9, "events": 5, "top": "x"}}
    early = build_radar(counts, 100, [snap(1, 2), snap(2, 2)])
    assert not early["ready"] and early["topics"][0]["state"] == "累積中"
    assert build_radar(counts, 100, [snap(i, 2) for i in (1, 2, 3)])["topics"][0]["state"] == "升溫"


def test_radar_normalises_by_volume():
    # 今天只收到一半的資料，主題則數也減半：不是降溫
    row = build_radar({"晶片": {"count": 5, "events": 5, "top": ""}}, 50, [snap(i, 10) for i in range(1, 8)])["topics"][0]
    assert row["state"] == "持平"


def test_topic_file_filters_entertainment():
    book = TopicBook(TOPICS)
    assert "晶片與半導體" in book.topics_of(["英伟达发布新款 GPU"])
    assert book.topics_of(["OpenAI 贊助某明星演唱會"]) == []


def test_story_tracked_over_days_and_hotlist_never_leads(tmp_path):
    trends = str(tmp_path / "trends")
    title = "歐盟對 OpenAI 展開資料保護調查"
    for back in (2, 1):
        day = NOW - timedelta(days=back)
        a = [art(title, "甲", seen_at=day.isoformat())]
        r = analyze(a, [], day, TOPICS, trends)
        save_snapshot(day, r["counts"], r["total"], r["stories"], trends)
    hot = [HotItem("蘋果宣布收購鴻蒙車機團隊", p, p, "https://h.test", [1, 1, 1], 9) for p in ("zhihu", "ithome", "cls")]
    r = analyze([art(title, "甲")], hot, NOW, TOPICS, trends)
    tracked = next(s for s in r["stories"] if s.articles)
    assert tracked.days_tracked == 3
    picked = assemble_pool(r["stories"], 10, 2)
    assert [s.title for s in picked] == [title]  # 只有熱榜、沒有精選來源的事件不能入選
    assert len(r["gap"]) == 1


# --- 收集資料庫 ---

def test_store_merges_two_days_and_keeps_first_seen(tmp_path):
    store = RadarStore(str(tmp_path / "output"))
    try:
        e = {"title": "標題甲", "link": "https://x.test/1", "summary": "摘要", "published_ts": None}
        yesterday = NOW - timedelta(hours=12)
        store.save_feeds({"f": [e]}, {"f": "甲"}, yesterday)
        store.save_feeds({"f": [e], "g": None}, {"f": "甲", "g": "乙"}, NOW)
        got, = store.load_feeds(NOW, 48)["f"]
        assert got["first_seen"] == yesterday
    finally:
        store.close()


# --- 原文補全 ---

def test_extract_body_prefers_article_and_drops_chrome():
    page = ("<nav><p>首頁 關於我們 聯絡我們 訂閱電子報</p></nav><p>側欄推薦文章的一段文字內容</p>"
            f"<article><p>{'正文內容。' * 80}</p><script>var a='不該出現的程式碼內容';</script></article>")
    body = extract_body(page)
    assert "正文內容" in body and "首頁" not in body and "側欄" not in body and "程式碼" not in body


# --- 審稿 ---

@pytest.mark.parametrize("text,source,expected", [
    ("投資 813 億美元", "a $81.3 billion investment", []),
    ("營收 10 億美元", "revenue hit $1 billion", []),
    ("成長 10%", "只有 1 家公司", ["10"]),
    ("共 1,250 家", "共 1250 家", []),
    ("成長 37%", "成長 35%", ["37"]),
    ("分成 3 件事", "", []),
])
def test_unsupported_numbers(text, source, expected):
    assert unsupported_numbers(text, [source]) == expected


def test_numbers_checked_against_cited_source_only():
    texts = {"S01": "成長 35%", "S02": "成長 48%"}
    assert check_overview_numbers("甲公司成長 48%[S01]。", texts) == ["48"]
    assert check_overview_numbers("甲公司成長 35%[S01]。", texts) == []


def test_worn_titles_are_rejected():
    recent = ["當模型變便宜，利潤池移往驗證層", "當代理人普及，價值流向編排層", "當晶片過剩，利潤池轉向雲端"]
    assert title_objections("當開源追上閉源，利潤池移往通路", recent)
    assert title_objections("台積電熊本二廠定案，車廠多了在地選項", recent) == []
    review = review_draft({"overview": "# 當開源追上閉源，利潤池移往通路\n\n內文"}, {}, recent)
    assert "利潤池" in revision_request(review)


# --- 要聞 ---

def test_briefs_reject_unknown_story_and_cross_story_sources():
    a, b = Story(articles=[art("甲事件", "甲")]), Story(articles=[art("乙事件", "乙")])
    stories = assemble_pool([a, b], 5, 0)
    cmap = {f"S0{i}": {"canonical_url": s.selected[0]["url"], "title": s.title, "source_name": s.sources[0]}
            for i, s in enumerate(stories, 1)}
    raw = [{"story_id": "T01", "headline": "標題", "what": "事實[S01]。", "source_ids": ["S02"]},
           {"story_id": "T77", "headline": "編造", "what": "編造"}, "垃圾"]
    out, = build_briefs(raw, stories, cmap, {"S01": "", "S02": ""})
    assert [s["source_id"] for s in out["sources"]] == ["S01"]
    assert "[S01]" not in out["what"]
    assert "T01｜S01" in story_briefing(stories, cmap)


# --- 版面 ---

ISSUE = {
    "briefs": [{"headline": "要聞標題", "what": "發生的事。", "why": "影響。", "unknown": "未知。", "evidence_text": "2 個獨立來源",
                "unverified_numbers": ["99"], "sources": [{"source_name": "甲", "url": "https://x.test/1"},
                                                         {"source_name": "壞", "url": "javascript:alert(1)"}]}],
    "radar": {"ready": True, "baseline_days": 7, "topics": [
        {"topic": "晶片", "state": "升溫", "count": 9, "baseline": 3.0, "top": "代表 <b>事件</b>"}]},
    "attention_gap": [{"title": "熱門話題", "url": "https://h.test", "platforms": ["知乎"]}],
    "coverage": {"sources_tried": 3, "sources_ok": 2, "failed_sources": ["丙"], "articles_scanned": 50,
                 "hot_items_scanned": 200, "unverified_numbers": []},
}


def test_newsletter_without_new_fields_is_unchanged():
    base = format_newsletter_markdown([], overview="內文。", now_str="t")
    assert base == format_newsletter_markdown([], overview="內文。", now_str="t", issue={"overview": "內文。"})
    assert "今日要聞" not in base


def test_newsletter_renders_new_sections():
    md = format_newsletter_markdown([], overview="內文。", now_str="t", issue=ISSUE)
    for text in ("### 要聞標題", "**為什麼重要**：影響。", "2 個獨立來源｜來源：[甲](https://x.test/1)", "99 未能在來源中比對到",
                 "**升溫｜晶片**：今日 9 則，近期平均 3 則", "[熱門話題](https://h.test) · 知乎", "未取得：丙。"):
        assert text in md


def test_site_renders_new_sections_and_escapes(tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    data = {"overview": "# 測試標題夠長的一篇專欄\n\n" + "內文段落。" * 40, "citation_sources": [], **ISSUE}
    (archive / "distilled_2026-12-23_073000.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    (archive / "distilled_2026-12-22_073000.json").write_text(
        json.dumps({"overview": data["overview"], "citation_sources": []}, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "site"
    SiteBuilder(load_posts(str(archive)), load_site_config(), str(out)).build()
    page = (out / "posts/2026-12-23/index.html").read_text(encoding="utf-8")
    assert "今日要聞" in page and "趨勢雷達" in page and "熱榜溫差" in page
    assert "javascript:" not in page and "代表 &lt;b&gt;" in page
    assert "今日要聞" in (out / "index.html").read_text(encoding="utf-8")
    assert "今日要聞" not in (out / "posts/2026-12-22/index.html").read_text(encoding="utf-8")

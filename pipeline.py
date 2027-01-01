"""
QuietRadar 出刊流程。

各階段的實作都在 quietradar/ 套件，這裡只負責順序與失敗時的處置：
收集（TrendRadar 資料庫）→ 事件聚合 → 趨勢 → 候選池 → 原文補全 → LLM 撰稿與審稿 → 來源查核 → 存檔 → 推播

  python pipeline.py            出刊
  python pipeline.py --collect  只收集，不呼叫 LLM、不推播（一天可多次）
  python pipeline.py --test     測試產出，不寫入存檔與防重紀錄
  python pipeline.py --force    忽略防重，重新出刊
  python pipeline.py --doctor   環境體檢
"""
import argparse
import json
import logging
import os
import re
import sys
import time  # noqa: F401  （測試以 pipeline.time / pipeline.httpx 攔截等待與網路）
from typing import Any, Dict, List, Optional, Tuple

import httpx  # noqa: F401
import yaml
from dotenv import load_dotenv
from sqlalchemy import Column, DateTime, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from quietradar.bark import (  # noqa: F401
    DEFAULT_BARK_CHUNK_CEILING,
    SimpleBarkNotifier,
    chunk_markdown_lossless,
    split_markdown_for_bark,
)
from quietradar.briefs import build_briefs, story_briefing
from quietradar.collector import (  # noqa: F401
    RadarStore,
    collect,
    fetch_hotlist,
    fetch_sources,
    get_with_transient_retry,
)
from quietradar.editor import (  # noqa: F401
    DEFAULT_LLM_MODEL,
    DEFAULT_MAX_TOKENS,
    FALLBACK_LLM_MODELS,
    REASONING_MAX_TOKENS,
    TARGET_OVERVIEW_MAX_CHARS,
    CitationProvenanceError,
    SimpleLLMDistiller,
    SpeakHumanCleaner,
    build_further_reading,
    build_llm_context,
    build_llm_payload,
    clean_signal_texts,
    extract_source_ids,
    extract_source_tokens,
    find_banned_body_phrases,
    load_prompt_template,
    rate_limit_wait_seconds,
    resolve_overview_citations,
    strip_source_codes,
    strip_structure_labels,
    validate_llm_output,
)
from quietradar.enrich import enrich_articles
from quietradar.factcheck import check_overview_numbers, review_draft, revision_request
from quietradar.newsletter import (  # noqa: F401
    format_newsletter_markdown,
    generate_newsletter_file,
    to_superscript_citations,
)
from quietradar.stories import Story, assemble_pool
from quietradar.text import (  # noqa: F401
    clean_feed_title,
    get_taipei_now,
    iter_strings,
    normalize_url,
    sanitize_taiwan_terms,
    scrub_urls,
)
from quietradar.trends import analyze, save_snapshot
from signal_ledger import (
    format_historical_signals_context,
    load_daily_signals,
    load_recent_signals,
    reconcile_and_build_signals,
    save_daily_signals,
)
from topic_planner import format_topic_plan_context, load_recent_topics, normalize_topic

# 確保 Windows 控制台輸出支援 UTF-8 (Emoji 與繁體中文)
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("QuietRadar")

MAX_SIGNALS = 6

# ---------------------------------------------------------------------------
# 防重資料庫：記錄哪些文章已經寫進過往期數
# ---------------------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./quietradar.db")
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class ProcessedArticle(Base):
    __tablename__ = "processed_articles"

    id = Column(Integer, primary_key=True, index=True)
    sha256_hash = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(512))
    url = Column(String(1024))
    user_id = Column(String(64), default="default")
    created_at = Column(DateTime, default=get_taipei_now)


Base.metadata.create_all(bind=engine)


def is_article_processed(session, sha256: str) -> bool:
    return session.query(ProcessedArticle).filter_by(sha256_hash=sha256).first() is not None


def record_processed_articles(session, articles: List[Dict[str, Any]]) -> None:
    for a in articles:
        if not is_article_processed(session, a["sha256"]):
            session.add(ProcessedArticle(sha256_hash=a["sha256"], title=a["title"][:512], url=a["url"][:1024]))
    session.commit()


# ---------------------------------------------------------------------------
# 各階段
# ---------------------------------------------------------------------------

def load_config(path: str = "sources.yaml") -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        logger.error(f"❌ 找不到 {path} 設定檔！")
        return None
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def gather(config: Dict[str, Any], test_mode: bool) -> Tuple[List[Dict[str, Any]], List[Any], Dict[str, Any]]:
    """即時抓取加上先前安靜收集到的資料。收集資料庫或熱榜出問題時，退回只用即時 RSS，不影響出刊。"""
    settings = config.get("pipeline_settings", {})
    store: Optional[RadarStore] = None
    try:
        store = RadarStore()
    except Exception as e:
        logger.warning(f"⚠️ 收集資料庫無法開啟，本期只使用即時 RSS: {e}")

    articles, stats = fetch_sources(config.get("sources", []), profile=config.get("profile", {}),
                                    pipeline_settings=settings, return_stats=True, store=store, persist=not test_mode)
    hot_items: List[Any] = []
    if store:
        try:
            if not test_mode:  # 測試模式只讀已收集的熱榜，不寫入
                stats["hotlist"] = fetch_hotlist(config.get("hotlist", {}), store)
            hot_items = store.load_hotlist(get_taipei_now(), hours=24)
        except Exception as e:
            logger.warning(f"⚠️ 熱榜讀取失敗（不影響專欄）: {e}")
        store.close()
    logger.info(f"📥 收集完成：候選文章 {len(articles)} 篇、熱榜條目 {len(hot_items)} 則")
    return articles, hot_items, stats


def sample_article() -> Dict[str, Any]:
    return {
        "source_name": "範例來源",
        "title": "測試樣本：AI Agent 工作流的企業落地實踐",
        "url": "https://example.com/test-article-1",
        "summary": "這是一篇用於 OUTPUT 測試的範例文章，探討企業如何運用自動化管線降低營運工時。",
        "sha256": "mock_hash_001",
        "relevance_score": 5,
    }


def select_stories(stories: List[Story], settings: Dict[str, Any]) -> List[Story]:
    max_pool = settings.get("max_candidate_pool", 20)
    quota = settings.get("serendipity_quota")
    if quota is None:
        quota = max(2, int(max_pool * settings.get("serendipity_ratio", 0.28)))
    if not settings.get("serendipity_enabled", True):
        quota = 0
    return assemble_pool(stories, max_pool, quota, per_source=settings.get("max_articles_per_source", 3))


def source_texts(candidate_map: Dict[str, Any], articles: List[Dict[str, Any]]) -> Dict[str, str]:
    """數字查核用的原文；附上發布日與今天日期，日期不算「查無出處」。"""
    by_url = {a["url"]: a for a in articles}
    today = get_taipei_now().strftime("%Y-%m-%d")
    out = {}
    for sid, c in candidate_map.items():
        a = by_url.get(c["canonical_url"], {})
        out[sid] = f"{a.get('title', '')} {a.get('summary', '')} {a.get('seen_at', '')[:10]} {today}"
    return out


def make_reviewer(candidate_map: Dict[str, Any], texts: Dict[str, str], recent_titles: List[str]):
    """審稿：來源代碼違規、查無出處的數字、重複的標題論點，都先退回修改一次。"""
    def reviewer(draft: Dict[str, Any]) -> Tuple[int, str]:
        review = review_draft(draft, texts, recent_titles)
        problems, request = len(review["numbers"]) + len(review["title"]), revision_request(review)
        try:
            validate_llm_output(draft, candidate_map)
        except CitationProvenanceError as e:
            problems += 100  # 來源違約會讓整期無法出刊，任何修改稿都比它好
            request = (request or "這份稿子有以下問題，請修正後重新輸出完整的 JSON 物件（格式與欄位不變）：") + (
                f"\n- 來源標註不合規：{e}。只能使用候選清單中的 [S01] 格式代碼，不得出現網址。")
        return problems, request
    return reviewer


def write_distilled(data: Dict[str, Any], archive: bool) -> None:
    paths = ["latest_distilled.json"]
    if archive:
        archive_dir = os.path.join("data", "archive")
        os.makedirs(archive_dir, exist_ok=True)
        paths.append(os.path.join(archive_dir, f"distilled_{get_taipei_now().strftime('%Y-%m-%d_%H%M%S')}.json"))
    for path in paths:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# 出刊
# ---------------------------------------------------------------------------

def run_pipeline(test_mode: bool = False, force: bool = False) -> bool:
    logger.info(f"🚀 QuietRadar 啟動 {'[🧪 測試模式]' if test_mode else ''}{'[⚡ 強制模式]' if force else ''}")
    config = load_config()
    if config is None:
        return False
    settings = config.get("pipeline_settings", {})

    articles, hot_items, stats = gather(config, test_mode)
    if stats["sources_tried"] > 0 and stats["successful_sources"] == 0:
        if not articles and not test_mode:
            logger.error(f"❌ 全數 RSS 訂閱源連線失敗 (0/{stats['sources_tried']} 成功) 且無已收集資料，不發布空報告。")
            return False
        logger.warning("⚠️ 本次全數 RSS 連線失敗，改用先前收集到的文章")

    session = SessionLocal()
    try:
        return _publish(session, config, settings, articles, hot_items, stats, test_mode, force)
    finally:
        session.close()


def _publish(session, config: Dict[str, Any], settings: Dict[str, Any], articles: List[Dict[str, Any]],
             hot_items: List[Any], stats: Dict[str, Any], test_mode: bool, force: bool) -> bool:
    now = get_taipei_now()
    today = now.strftime("%Y-%m-%d")

    # 1. 防重：處理過的文章仍計入佐證與趨勢，只是不再送進模型
    for a in articles:
        a["processed"] = not force and is_article_processed(session, a["sha256"])
    fresh = sum(not a["processed"] for a in articles)
    logger.info(f"🔍 防重比對：新文章 {fresh} 篇，已處理 {len(articles) - fresh} 篇")
    if not fresh:
        if not test_mode:
            logger.info("✨ 沒有新文章需要處理，本次任務結束。要測試產出請加上 --test。")
            return True
        logger.warning("🧪 沒有新文章，測試模式改用既有文章或內建樣本")
        articles = articles or [sample_article()]
        for a in articles:
            a["processed"] = False

    # 2. 事件聚合與趨勢（純計算）
    analysis = analyze(articles, hot_items, now)
    picked = select_stories(analysis["stories"], settings)
    candidates = [a for s in picked for a in s.selected]
    multi = sum(len(s.sources) > 1 for s in picked)
    logger.info(f"🧩 {len(articles)} 篇文章聚合後選出 {len(picked)} 個事件（{multi} 個有多來源佐證），"
                f"共 {len(candidates)} 篇送入模型，其中跨界 {sum(bool(a.get('is_serendipity')) for a in candidates)} 篇")
    if settings.get("fetch_full_text", True):
        stats["enriched"] = enrich_articles(candidates)

    # 3. 撰稿與審稿
    snippet_len = settings.get("content_snippet_length", 1400)
    candidate_map, payload = build_llm_context(candidates, snippet_length=snippet_len)
    texts = source_texts(candidate_map, candidates)
    history = format_historical_signals_context(load_recent_signals(days=30, max_signals=20))
    recent_titles: List[str] = []
    try:
        recent = load_recent_topics(days=14)
        recent_titles = [r["title"] for r in recent if r.get("title")]
        history = f"{history}\n\n{format_topic_plan_context(recent)}".strip()
    except Exception as e:
        logger.warning(f"⚠️ 選題備忘載入失敗（不影響出刊）: {e}")

    draft = SimpleLLMDistiller().distill(
        payload,
        config.get("profile", {}),
        custom_prompt=load_prompt_template(config),
        snippet_length=snippet_len,
        historical_context=history,
        briefing=story_briefing(picked, candidate_map),
        reviewer=make_reviewer(candidate_map, texts, recent_titles),
    )
    if not isinstance(draft, dict) or not (draft.get("overview") or "").strip():
        logger.warning("⚠️ 所有模型皆未產出合規內文，中斷本次任務：不產出報告、不推播、不記錄防重。")
        return False
    if isinstance(draft.get("signals"), list):
        draft["signals"] = draft["signals"][:MAX_SIGNALS]

    # 4. 來源契約：任何違規都不出刊
    try:
        validate_llm_output(draft, candidate_map)
        overview = draft["overview"]
        clean_signal_texts(draft.get("signals"))
        if settings.get("enable_two_stage_humanizer", True):
            overview = SpeakHumanCleaner().clean(overview)
            validate_llm_output({"overview": overview}, candidate_map)  # 洗滌不得損壞來源標籤
        briefs = build_briefs(draft.get("briefs"), picked, candidate_map, texts, limit=settings.get("max_briefs", 5))
        unverified = check_overview_numbers(overview, texts)
        overview, citations = resolve_overview_citations(overview, candidate_map)
    except CitationProvenanceError as e:
        logger.error(f"❌ [Provenance 驗證失敗] 輸出違反來源契約: {e}，中斷任務且絕不產出報告。")
        return False

    body_chars = len(re.sub(r"\s", "", re.sub(r"\[[⁰¹²³⁴⁵⁶⁷⁸⁹]+\]\([^)]*\)", "", overview)))
    if body_chars > TARGET_OVERVIEW_MAX_CHARS:
        logger.warning(f"⚠️ 專欄正文約 {body_chars} 字，超過 {TARGET_OVERVIEW_MAX_CHARS} 字目標")
    if unverified:
        logger.warning(f"⚠️ 專欄仍有 {len(unverified)} 個數字在引用來源中找不到，將於文末標示: {unverified}")
    used_ids = [c["source_id"] for c in citations] + [x["source_id"] for b in briefs for x in b["sources"]]
    further = build_further_reading(draft.get("further_reading"), candidate_map, used_ids)
    logger.info(f"🎯 專欄引用 {len(citations)} 則來源、要聞 {len(briefs)} 則、延伸閱讀 {len(further)} 則")

    # 5. 訊號帳本：必須先成功落盤，才能渲染與推播
    try:
        signals = reconcile_and_build_signals(
            raw_signals=draft.get("signals") or [], candidate_map=candidate_map, date_str=today,
            existing_daily_signals=load_daily_signals(today))
        save_daily_signals(signals, date_str=today, test_mode=test_mode)
    except Exception as e:
        logger.error(f"❌ [Signal Ledger 儲存失敗] {e}，中斷任務且絕不產出後續內容。")
        return False

    issue = {
        "date": today,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "overview": overview,
        "citation_sources": citations,
        "items": citations,
        "briefs": briefs,
        "radar": analysis["radar"],
        "attention_gap": analysis["gap"],
        "signal_count": len(signals),
        "signals": signals,
        "further_reading": further,
        "topic": normalize_topic(draft.get("topic"), overview),
        "coverage": {
            "sources_tried": stats.get("sources_tried", 0),
            "sources_ok": stats.get("successful_sources", 0),
            "failed_sources": stats.get("failed_sources", []),
            "articles_scanned": len(articles),
            "hot_items_scanned": len(hot_items),
            "stories_selected": len(picked),
            "unverified_numbers": unverified,
        },
        "time": now.strftime("%Y-%m-%d %H:%M"),
    }

    # 6. 存檔
    template = config.get("output_template", {})
    shown_signals = signals if settings.get("show_signals_in_newsletter", False) else None
    markdown = None
    try:
        markdown = generate_newsletter_file(citations, template=template, overview=overview, signals=shown_signals,
                                            archive=not test_mode, further_reading=further, issue=issue)
    except Exception as e:
        logger.error(f"❌ 生成電子報檔案失敗: {e}（Signal Ledger 已保留，跳過推播）")
    try:
        write_distilled(issue, archive=not test_mode)
    except Exception as e:
        logger.warning(f"⚠️ 寫入或封存 distilled json 失敗: {e}")
    if not test_mode:
        try:
            save_snapshot(now, analysis["counts"], analysis["total"], analysis["stories"])
        except Exception as e:
            logger.warning(f"⚠️ 趨勢快照寫入失敗: {e}")

    # 7. 推播；失敗不影響已存檔的內容
    bark_ok = False
    if markdown:
        try:
            bark_ok = SimpleBarkNotifier().send_digest(citations, template=template, overview=overview,
                                                       signals=shown_signals, full_markdown=markdown)
        except Exception as e:
            logger.error(f"❌ Bark 推播過程異常: {e}")

    if test_mode:
        logger.info("🧪 測試模式不寫入防重紀錄，可重複執行")
    else:
        record_processed_articles(session, candidates)

    if not markdown or not bark_ok:
        logger.error("❌ 交付失敗（電子報生成或 Bark 推播），返回非零狀態碼。")
        return False
    logger.info("🏁 出刊完成：latest_newsletter.md")
    return True


def run_collect() -> bool:
    """安靜收集：累積熱榜時間序列與 RSS 條目，不呼叫 LLM、不推播。"""
    config = load_config()
    if config is None:
        return False
    store = RadarStore()
    try:
        stats = collect(config, store)
    finally:
        store.close()
    hot = stats.get("hotlist", {})
    logger.info(f"🤫 安靜收集完成：RSS {stats['successful_sources']}/{stats['sources_tried']} 個來源、"
                f"熱榜 {hot.get('ok', 0)}/{hot.get('tried', 0)} 個平台")
    return stats["successful_sources"] > 0 or hot.get("ok", 0) > 0


def main() -> int:
    parser = argparse.ArgumentParser(description="QuietRadar 情報雷達")
    parser.add_argument("--test", "-t", action="store_true", help="測試產出，不寫入存檔與防重紀錄")
    parser.add_argument("--force", "-f", action="store_true", help="忽略防重紀錄，重新出刊")
    parser.add_argument("--collect", "-c", action="store_true", help="只收集資料，不呼叫 LLM、不推播")
    parser.add_argument("--doctor", "-d", action="store_true", help="環境體檢")
    args = parser.parse_args()
    if args.doctor:
        from quietradar.doctor import run_doctor
        ok = run_doctor(_count_processed)
    elif args.collect:
        ok = run_collect()
    else:
        ok = run_pipeline(test_mode=args.test, force=args.force)
    return 0 if ok else 1


def _count_processed() -> int:
    session = SessionLocal()
    try:
        return session.query(ProcessedArticle).count()
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())

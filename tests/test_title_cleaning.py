"""test_title_cleaning.py - RSS 來源標題確定性清洗 (clean_feed_title) 與指紋穩定性測試"""

import hashlib
from unittest.mock import MagicMock, patch

import pytest

from pipeline import clean_feed_title, fetch_sources, normalize_url, sanitize_taiwan_terms

TAILWIND = "周下載量1.1億的Tailwind，為什麼養不活自己？"


def test_duplicated_title_with_dangling_html_fragment():
    polluted = f"{TAILWIND}{TAILWIND} <div data-v-71c07323= class=abstract"
    assert clean_feed_title(polluted) == TAILWIND


def test_duplicated_title_separated_by_whitespace():
    assert clean_feed_title(f"{TAILWIND}  {TAILWIND}") == TAILWIND


def test_leading_decorative_emoji_stripped():
    title = "對話抖音前7號成員凌安：下一個十億級網路，可能不屬於人類"
    assert clean_feed_title(f"✨ {title}") == title
    assert clean_feed_title(f"🔥🚀  {title}") == title
    assert clean_feed_title(f"⭐️ {title}") == title


def test_html_unescape_and_complete_tags_removed():
    assert clean_feed_title("AT&amp;T 與 <b>OpenAI</b> 合作") == "AT&T 與 OpenAI 合作"
    assert clean_feed_title("&lt;p&gt;Hello World&lt;/p&gt;") == "Hello World"
    assert clean_feed_title("<a href='https://example.com'>連結標題</a>") == "連結標題"


def test_whitespace_collapsed():
    assert clean_feed_title("  Week \n\t Progress  ") == "Week Progress"


@pytest.mark.parametrize("title", [
    "Week Progress",
    "體驗「小豆」一週：國內最好的 PA，依然不夠「好用」｜AI 上新",
    "【深度】一人公司的現金流",
    "「引號」開頭的標題",
    "2026 年度回顧",
    "Why 1 < 2 still matters",
    "I <3 Rust",
    "bye bye",
    "哈哈哈哈",
    "no no no no",
])
def test_clean_titles_are_untouched(title):
    assert clean_feed_title(title) == title


def test_short_repetition_not_treated_as_duplicate():
    # 半長低於門檻者一律不動，避免誤傷疊字或短語
    assert clean_feed_title("加油加油") == "加油加油"
    assert clean_feed_title("abcde abcde") == "abcde abcde"
    assert clean_feed_title("abcdef abcdef") == "abcdef"


def test_never_returns_empty_string():
    assert clean_feed_title("✨") == "✨"
    assert clean_feed_title("<div class=abstract") == "<div class=abstract"
    assert clean_feed_title("<b></b>") == "<b></b>"
    assert clean_feed_title("") == ""
    assert clean_feed_title(None) == ""


def test_idempotent():
    polluted = f"✨ {TAILWIND}{TAILWIND} <div data-v-71c07323= class=abstract"
    once = clean_feed_title(polluted)
    assert once == TAILWIND
    assert clean_feed_title(once) == once


@patch("pipeline.httpx.Client")
def test_fetch_sources_cleans_title_but_keeps_legacy_fingerprint(mock_client_cls):
    """ingestion 套用清洗後，sha256 仍須等於清洗前的舊算法，已處理文章不會重新入池。"""
    link = "https://juejin.cn/post/7686054741464694826"
    rss = f"""<?xml version="1.0" encoding="utf-8"?>
    <rss version="2.0"><channel><title>Feed</title>
      <item>
        <title>{TAILWIND}{TAILWIND} &lt;div data-v-71c07323="" class="abstract"</title>
        <link>{link}</link>
        <description>內文摘要</description>
      </item>
    </channel></rss>""".encode("utf-8")

    mock_client = MagicMock()
    mock_client_cls.return_value.__enter__.return_value = mock_client
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = rss
    mock_resp.text = rss.decode("utf-8")
    mock_client.get.return_value = mock_resp

    articles = fetch_sources([{"name": "掘金熱門", "url": "https://example.com/feed", "enabled": True}])
    assert len(articles) == 1
    art = articles[0]
    assert art["title"] == sanitize_taiwan_terms(TAILWIND)

    legacy_title = sanitize_taiwan_terms(f"{TAILWIND}{TAILWIND} <div data-v-71c07323= class=abstract")
    expected = hashlib.sha256(f"{normalize_url(link)}|{legacy_title}".encode("utf-8")).hexdigest()
    assert art["sha256"] == expected

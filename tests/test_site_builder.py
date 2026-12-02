import json
import os
import xml.dom.minidom

import site_builder as sb


def make_issue(tmp_path, date, title, extra=None, stamp="080000"):
    data = {
        "date": date,
        "generated_at": f"{date}T08:00:00+08:00",
        "overview": (
            f"# {title}\n\n導言談算力與晶片[¹](https://a.example/1)。這意味著雲端的定價權正在移動，產業的重心跟著改變。\n\n"
            "### 第一節 <script>alert(1)</script>\n\n**關鍵判斷。** 事實一[¹](https://a.example/1)，事實二[²](https://b.example/2?x=1&y=2)。\n\n"
            "### 第二節\n\n第二節內容[²](https://b.example/2?x=1&y=2)。\n\n結尾段落。"
        ),
        "citation_sources": [
            {"citation_number": 1, "title": "這是一則比較長的來源標題這是一則比較長的來源標題 <div data-v=x class=abstract", "original_url": "https://a.example/1", "source_name": "甲站"},
            {"citation_number": 2, "title": "✨ 來源二", "original_url": "https://b.example/2?x=1&y=2", "source_name": "乙站"},
        ],
        "further_reading": [
            {"title": "延伸", "original_url": "https://c.example/3", "source_name": "丙站", "note": "值得一讀。"},
            {"title": "壞連結", "original_url": "javascript:alert(1)", "source_name": "x", "note": ""},
        ],
    }
    data.update(extra or {})
    (tmp_path / f"distilled_{date}_{stamp}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def build(tmp_path, monkeypatch):
    archive = tmp_path / "archive"
    archive.mkdir(exist_ok=True)
    out = tmp_path / "_site"
    monkeypatch.setattr(sb, "COVERS_DIR", str(tmp_path / "covers"))
    stats = sb.build_site(out_dir=str(out), config_path=str(tmp_path / "none.yaml"), archive_dir=str(archive))
    return out, stats


def test_clean_source_title():
    assert sb.clean_source_title("周下載量1.1億的Tailwind，為什麼養不活自己？周下載量1.1億的Tailwind，為什麼養不活自己？ <div data-v-7= class=abstract") == "周下載量1.1億的Tailwind，為什麼養不活自己？"
    assert sb.clean_source_title("✨ 對話抖音前7號成員") == "對話抖音前7號成員"
    assert sb.clean_source_title("") == "（無標題）"


def test_load_posts_picks_latest_per_day_and_skips_legacy(tmp_path):
    make_issue(tmp_path, "2026-01-01", "早上的版本談算力")
    make_issue(tmp_path, "2026-01-01", "晚上的版本談算力", stamp="200000")
    (tmp_path / "distilled_2026-01-02_080000.json").write_text(
        json.dumps({"overview": "### 舊版格式", "items": [], "time": "x"}), encoding="utf-8")
    (tmp_path / "distilled_2026-01-03_080000.json").write_text("not json", encoding="utf-8")

    posts = sb.load_posts(str(tmp_path))
    assert [p.title for p in posts] == ["晚上的版本談算力"]
    post = posts[0]
    assert post.category == "infrastructure"
    assert post.sources[0]["title"] == "這是一則比較長的來源標題" and post.sources[1]["title"] == "來源二"
    assert [f["title"] for f in post.further_reading] == ["延伸"]
    assert len(sb.load_posts(str(tmp_path), include_legacy=True)) == 2  # 明確開啟才收舊版格式


def test_markdown_is_escaped_and_citations_link_to_sources(tmp_path):
    make_issue(tmp_path, "2026-01-01", "標題")
    post = sb.load_posts(str(tmp_path))[0]
    assert "<script>" not in post.body_html and "&lt;script&gt;" in post.body_html
    assert '<sup class="cite"><a href="#src-2"' in post.body_html
    assert "<strong>關鍵判斷。</strong>" in post.body_html
    assert "https://" not in post.body_html  # 內文角注只連到文末來源
    assert [s["cites"] for s in post.sections] == [[1, 2], [2]]
    assert post.cite_counts == {1: 2, 2: 2}
    assert not post.body_html.startswith("<h1")


def test_llm_topic_is_used_when_present(tmp_path):
    make_issue(tmp_path, "2026-01-01", "標題", extra={"topic": {
        "category": "agents", "tags": ["代理人", "工作流", "授權"], "dek": "這是一段由模型提供、長度足夠的導讀文字，用來說明本期的核心論點。"}})
    post = sb.load_posts(str(tmp_path))[0]
    assert post.category == "agents" and post.tags[0] == "代理人"
    assert post.dek.startswith("這是一段由模型提供")


def test_build_site_outputs_complete_site(tmp_path, monkeypatch):
    archive = tmp_path / "archive"
    archive.mkdir()
    make_issue(archive, "2026-01-01", "第一篇談算力與晶片")
    make_issue(archive, "2026-01-02", "第二篇談開源與開發者")
    out, stats = build(tmp_path, monkeypatch)
    assert stats["posts"] == 2

    for rel in ["index.html", "archive/index.html", "about/index.html", "feed.xml", "sitemap.xml", "robots.txt",
                "404.html", ".nojekyll", "assets/style.css", "posts/2026-01-01/index.html",
                "assets/covers/2026-01-02.svg", "category/infrastructure/index.html"]:
        assert (out / rel).is_file(), rel

    xml.dom.minidom.parse(str(out / "feed.xml"))
    xml.dom.minidom.parse(str(out / "sitemap.xml"))
    xml.dom.minidom.parse(str(out / "assets/covers/2026-01-01.svg"))

    home = (out / "index.html").read_text(encoding="utf-8")
    assert home.index("第二篇談開源與開發者") < home.index("第一篇談算力與晶片")  # 新的在前

    page = (out / "posts/2026-01-01/index.html").read_text(encoding="utf-8")
    assert 'id="src-1"' in page and "本文脈絡" in page and "由 AI 依上列來源撰寫" in page
    assert "javascript:" not in page and "<script>alert" not in page
    assert 'href="../../assets/style.css"' in page
    # 站內連結全部相對路徑，放在子路徑（GitHub Pages 專案站）也能運作
    for href in __import__("re").findall(r'href="(\.\./[^"#]*)"', page):
        target = os.path.normpath(os.path.join(out, "posts/2026-01-01", href))
        assert os.path.exists(target), href


def test_build_is_deterministic_and_empty_archive_still_builds(tmp_path, monkeypatch):
    out, stats = build(tmp_path, monkeypatch)
    assert stats["posts"] == 0 and "尚無文章" in (out / "index.html").read_text(encoding="utf-8")
    assert sb.cover_svg("a|b", "agents") == sb.cover_svg("a|b", "agents")
    assert sb.cover_svg("a|b", "agents") != sb.cover_svg("a|c", "agents")


def test_ai_cover_is_optional_and_validated(tmp_path, monkeypatch):
    make_issue(tmp_path, "2026-01-01", "標題")
    post = sb.load_posts(str(tmp_path))[0]
    covers = tmp_path / "covers"

    monkeypatch.delenv("IMAGE_API_KEY", raising=False)
    assert sb.generate_ai_cover(post, str(covers)) is None  # 沒金鑰就不呼叫

    class Resp:
        def __init__(self, payload): self.payload = payload
        def raise_for_status(self): pass
        def json(self): return self.payload

    class Client:
        def __init__(self, b64): self.b64, self.calls = b64, []
        def post(self, url, headers=None, json=None):
            self.calls.append((url, json))
            return Resp({"data": [{"b64_json": self.b64}]})

    import base64
    monkeypatch.setenv("IMAGE_API_KEY", "k")
    monkeypatch.setenv("IMAGE_BASE_URL", "https://img.example/v1")
    bad = Client(base64.b64encode(b"<html>not an image</html>").decode())
    assert sb.generate_ai_cover(post, str(covers), client=bad) is None
    assert not covers.exists() or not list(covers.iterdir())

    good = Client(base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 16).decode())
    path = sb.generate_ai_cover(post, str(covers), client=good)
    assert path.endswith("2026-01-01.png") and good.calls[0][0] == "https://img.example/v1/images/generations"
    assert "標題" in good.calls[0][1]["prompt"]
    assert sb.find_ai_cover("2026-01-01", str(covers)) == path

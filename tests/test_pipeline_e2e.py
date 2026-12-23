"""
端對端：以本機假伺服器扮演 RSS、原文網頁、newsnow 熱榜與 LLM，跑完整的收集與出刊流程。
不連外部網路，但 TrendRadar 的抓取器、SQLite 儲存與所有出刊邏輯都是真的。
"""
import json
import os
import shutil
import threading
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import pytest
import yaml
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import pipeline
from quietradar.collector import RadarStore
from quietradar.text import get_taipei_now

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FULL_TEXT = "台積電表示，熊本二廠將於 2028 年量產 6 奈米製程，投資金額為 139 億美元，日本政府補助上限為 7320 億日圓。" * 8

FEEDS = {
    "a": ("甲科技", [("台積電熊本二廠宣布 2028 年量產 6 奈米", "熊本二廠進度更新。", "/page/a1")]),
    "b": ("乙財經", [("台積電熊本二廠 2028 年量產，投資 139 億美元", "投資金額公布，達 139 億美元。", "/page/b1"),
                   ("歐盟對雲端業者展開資料主權調查", "歐盟執委會啟動調查，涉及 3 家雲端業者。", "/page/b2")]),
    "c": ("丙農業", [("水稻基因編輯田間試驗增產 18%", "研究團隊在 42 個試驗田完成測試，平均增產 18%。", "/page/c1")]),
}
HOT = {"zhihu": ["台积电熊本二厂2028年量产6纳米", "某明星演唱会门票秒空"],
       "ithome": ["台积电熊本二厂宣布2028年量产", "英伟达新款 GPU 遭多国监管调查"],
       "cls": ["英伟达新款 GPU 遭多国监管调查"]}


def column(extra: str = "") -> str:
    para = "台積電確認熊本二廠將在 2028 年量產 6 奈米製程，投資金額為 139 億美元[S01]。" + "這可能意味著日本客戶會更早與它討論產能安排，但補助條件仍有變數。" * 6
    return (f"# 台積電熊本二廠定案，日本車廠多了一個在地選項\n\n{para}\n\n### 投資金額背後的補助條件\n\n{para}{extra}"
            f"\n\n### 時程仍可能延後\n\n{para}\n\n接下來要看補助契約是否如期簽訂。")


class Fake(BaseHTTPRequestHandler):
    llm_requests: list = []
    drafts: list = []
    down: set = set()

    def log_message(self, *args):
        pass

    def reply(self, body, ctype="text/html; charset=utf-8", status=200):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        base = f"http://127.0.0.1:{self.server.server_port}"
        key = url.path.rsplit("/", 1)[-1]
        if url.path.startswith("/feed/"):
            if key in self.down:
                return self.reply("not found", status=404)
            now = format_datetime(get_taipei_now())
            items = "".join(f"<item><title>{t}</title><link>{base}{link}</link><description>{d}</description>"
                            f"<pubDate>{now}</pubDate></item>" for t, d, link in FEEDS[key][1])
            return self.reply(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>{items}</channel></rss>',
                              "application/rss+xml")
        if url.path == "/page/a1":
            return self.reply(f"<html><nav><p>選單選單選單選單選單選單</p></nav><article><p>{FULL_TEXT}</p></article></html>")
        if url.path == "/hot":
            pid = parse_qs(url.query)["id"][0]
            return self.reply(json.dumps({"status": "success", "items": [
                {"title": t, "url": f"https://example.com/{pid}/{i}"} for i, t in enumerate(HOT[pid])]}), "application/json")
        self.reply("not found", status=404)

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.llm_requests.append(payload)
        draft = Fake.drafts[min(len(Fake.llm_requests), len(Fake.drafts)) - 1]
        body = draft(payload) if callable(draft) else draft
        chunk = {"choices": [{"delta": {"content": json.dumps(body, ensure_ascii=False)}, "finish_reason": "stop"}]}
        self.reply(f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n", "text/event-stream")


def make_draft(payload, extra=""):
    """像真的模型一樣，從提示中的候選清單找出來源代碼。"""
    system = payload["messages"][0]["content"]
    story = next(ln for ln in system.splitlines() if ln.startswith("- T") and "熊本" in ln)
    story_id, codes = story[2:].split("｜")[:2]
    return {
        "overview": column(extra).replace("S01", codes.split("、")[0]),
        "briefs": [
            {"story_id": story_id, "headline": "台積電熊本二廠 2028 年量產", "what": "台積電公布熊本二廠時程，投資 139 億美元。",
             "why": "日本車用晶片客戶多了在地產能。", "unknown": "補助契約尚未簽訂。", "source_ids": codes.split("、")},
            {"story_id": "T99", "headline": "不存在的事件", "what": "模型編造", "why": "", "unknown": "", "source_ids": ["S01"]},
        ],
        "signals": [], "further_reading": [],
        "topic": {"category": "infrastructure", "tags": ["台積電"], "dek": "台積電熊本二廠定案，日本車廠多了在地產能選項，但補助條件仍有變數。"},
    }


@pytest.fixture
def world(tmp_path, monkeypatch):  # 工作目錄由 conftest 隔離到 tmp_path
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    Fake.llm_requests, Fake.drafts, Fake.down = [], [make_draft], set()
    shutil.copytree(os.path.join(ROOT, "config"), tmp_path / "config")
    config = {
        "pipeline_settings": {"enable_two_stage_humanizer": False},
        "profile": {"interests": ["晶片"], "negative_topics": []},
        "sources": [{"name": n, "url": f"{base}/feed/{k}", "serendipity": k == "c"} for k, (n, _) in FEEDS.items()],
        "hotlist": {"api_url": f"{base}/hot", "request_interval_ms": 0,
                    "platforms": [{"id": "zhihu", "name": "知乎"}, {"id": "ithome", "name": "IT之家"}, {"id": "cls", "name": "財聯社"}]},
        "output_template": {"header": "> {time}\n---", "overview": "{overview}\n\n---", "footer": ""},
    }
    (tmp_path / "sources.yaml").write_text(yaml.dump(config, allow_unicode=True), encoding="utf-8")
    for k, v in {"LLM_API_KEY": "k", "LLM_BASE_URL": base, "LLM_MODEL": "fake/model", "NO_PROXY": "127.0.0.1",
                 "no_proxy": "127.0.0.1"}.items():
        monkeypatch.setenv(k, v)
    engine = create_engine(f"sqlite:///{tmp_path}/q.db")
    pipeline.Base.metadata.create_all(engine)
    monkeypatch.setattr(pipeline, "SessionLocal", sessionmaker(bind=engine))
    pushed = []
    with patch("pipeline.SimpleBarkNotifier.send_digest", side_effect=lambda *a, **k: pushed.append(k) or True):
        yield tmp_path, pushed
    server.shutdown()


def read_issue(path):
    return json.loads((path / "latest_distilled.json").read_text(encoding="utf-8"))


def test_publish_full_issue(world):
    path, pushed = world
    assert pipeline.run_pipeline()
    issue = read_issue(path)

    brief, = issue["briefs"]  # 不存在的事件 T99 被丟棄
    assert brief["evidence"]["source_count"] == 2
    assert set(brief["evidence"]["platforms"]) == {"知乎", "IT之家"}
    assert brief["unverified_numbers"] == []
    assert [g["title"] for g in issue["attention_gap"]] == ["輝達新款 GPU 遭多國監管調查"]
    assert issue["radar"]["ready"] is False
    assert issue["coverage"]["sources_ok"] == 3 and issue["coverage"]["unverified_numbers"] == []

    # 原文補全有送進模型
    assert "7320" in Fake.llm_requests[0]["messages"][1]["content"]
    md = pushed[0]["full_markdown"]
    order = [md.index(x) for x in ("# 台積電熊本二廠定案", "## 今日要聞", "## 趨勢雷達", "## 熱榜溫差", "資料透明度")]
    assert order == sorted(order)
    assert "2 個獨立來源" in md and "演唱會" not in md
    assert len(list((path / "data" / "trends").glob("*.json"))) == 1

    # 再跑一次：沒有新文章，不重複出刊
    assert pipeline.run_pipeline()
    assert len(pushed) == 1 and len(Fake.llm_requests) == 1


def test_fabricated_number_is_sent_back_once(world):
    path, _ = world
    Fake.drafts = [lambda p: make_draft(p, "預估帶動 8,765 億日圓商機。"), make_draft]
    assert pipeline.run_pipeline()
    assert len(Fake.llm_requests) == 2
    assert "8,765" in Fake.llm_requests[1]["messages"][-1]["content"]
    assert "8,765" not in read_issue(path)["overview"]


def test_number_still_unverified_is_disclosed(world):
    path, pushed = world
    Fake.drafts = [lambda p: make_draft(p, "預估帶動 8,765 億日圓商機。")]
    assert pipeline.run_pipeline()
    assert len(Fake.llm_requests) == 2  # 只退一次，不無限重試
    assert read_issue(path)["coverage"]["unverified_numbers"] == ["8,765"]
    assert "8,765 未能在引用來源中比對到" in pushed[0]["full_markdown"]


def test_invalid_citation_never_published(world):
    path, pushed = world
    Fake.drafts = [lambda p: make_draft(p, "另有報導指出產能吃緊[S77]。")]
    assert not pipeline.run_pipeline()
    assert not pushed and not (path / "latest_distilled.json").exists()


def test_collect_is_silent_and_feeds_later_issue(world):
    path, pushed = world
    assert pipeline.run_collect()
    assert not Fake.llm_requests and not pushed and not (path / "data").exists()
    Fake.down = {"a", "b", "c"}  # 出刊時所有 RSS 都掛掉，仍能用先前收集到的文章出刊
    with patch("quietradar.collector.time.sleep"):
        assert pipeline.run_pipeline()
    issue = read_issue(path)
    assert issue["coverage"]["sources_ok"] == 0 and issue["coverage"]["failed_sources"] == ["甲科技", "乙財經", "丙農業"]
    assert issue["briefs"][0]["evidence"]["source_count"] == 2


def test_test_mode_leaves_no_trace(world):
    path, _ = world
    assert pipeline.run_pipeline(test_mode=True)
    assert not (path / "data").exists()
    store = RadarStore()
    try:
        assert store.load_feeds(get_taipei_now(), 48) == {}
    finally:
        store.close()
    session = pipeline.SessionLocal()
    assert session.query(pipeline.ProcessedArticle).count() == 0
    session.close()

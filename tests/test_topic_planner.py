import json

import topic_planner as tp

OVERVIEW = (
    "# 當推理成本下降，雲端廠商的定價權開始鬆動\n\n"
    "一家雲端廠商把推理價格砍半[S01]，另一家晶片公司公布新的資料中心訂單[S02]。"
    "兩件事放在一起看，算力的供給正在改變誰能決定價格這件事的答案。\n\n"
    "### 一張報價單的變化\n\n算力與晶片的成本結構正在改變[S01]。\n"
)


def test_extract_title_and_dek():
    assert tp.extract_title(OVERVIEW) == "當推理成本下降，雲端廠商的定價權開始鬆動"
    dek = tp.derive_dek(OVERVIEW)
    assert "[S0" not in dek and dek.endswith("。")
    assert "算力的供給" in dek


def test_normalize_topic_falls_back_when_llm_gives_nothing():
    topic = tp.normalize_topic(None, OVERVIEW)
    assert topic["category"] == "infrastructure"
    assert topic["tags"] and len(topic["tags"]) <= 5
    assert topic["dek"]


def test_normalize_topic_keeps_valid_llm_fields_and_rejects_bad_ones():
    good = tp.normalize_topic(
        {"category": "platform", "tags": ["雲端", "定價權", "推理成本"], "dek": "算力變便宜之後，決定價格的人換了一批，這是本期要談的結構變化。"},
        OVERVIEW,
    )
    assert good["category"] == "platform"
    assert good["tags"] == ["雲端", "定價權", "推理成本"]
    assert good["dek"].startswith("算力變便宜")

    bad = tp.normalize_topic({"category": "不存在", "tags": ["<b>", "x"], "dek": "太短"}, OVERVIEW)
    assert bad["category"] in tp.CATEGORIES
    assert all("<" not in t for t in bad["tags"])
    assert len(bad["dek"]) >= 20


def test_recent_topics_use_latest_version_per_day_and_build_plan(tmp_path):
    def dump(name, title):
        (tmp_path / name).write_text(json.dumps({"overview": f"# {title}\n\n內文談開源與開發者。"}, ensure_ascii=False), encoding="utf-8")

    dump("distilled_2026-01-01_080000.json", "舊版標題談開源")
    dump("distilled_2026-01-01_200000.json", "新版標題談開源")
    dump("distilled_2026-01-02_080000.json", "開源權重的下一步")
    dump("distilled_2026-01-03_080000.json", "開發者與開源社群")
    (tmp_path / "distilled_2026-01-04_080000.json").write_text("", encoding="utf-8")  # 壞檔不可中斷

    recent = tp.load_recent_topics(days=7, archive_dir=str(tmp_path))
    assert [t["date"] for t in recent] == ["2026-01-03", "2026-01-02", "2026-01-01"]
    assert recent[-1]["title"] == "新版標題談開源"

    plan = tp.format_topic_plan_context(recent)
    assert "新版標題談開源" in plan
    assert "過度集中" in plan and "開源與開發者（3 期）" in plan
    assert "近期沒寫過的分類" in plan
    assert tp.format_topic_plan_context([]) == ""


def test_topic_schema_prompt_lists_every_category():
    text = tp.topic_schema_prompt()
    assert all(slug in text for slug in tp.CATEGORIES)

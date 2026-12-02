"""
自動選題（Topic Planner）

負責三件事，全部是確定性邏輯，不呼叫 LLM：
1. 定義網站的分類法（taxonomy），供 LLM 選題與網站導覽共用。
2. 讀取近期已出刊的主線，組成「選題備忘」注入 LLM，避免連續多天寫同一個論點。
3. 正規化 LLM 回傳的 topic（分類、標籤、導讀）；LLM 沒給或給錯時，用關鍵詞規則補上。
"""
import glob
import json
import os
import re
from collections import Counter
from typing import Any, Dict, List, Optional

DEFAULT_ARCHIVE_DIR = os.path.join("data", "archive")

# slug -> 顯示名稱、說明、分類用關鍵詞（小寫比對）
CATEGORIES: Dict[str, Dict[str, Any]] = {
    "ai-business": {
        "name": "AI 商業化",
        "desc": "訂閱、計價、配額與營收：AI 怎麼收錢、錢流向哪裡。",
        "keywords": ["商業化", "訂閱", "定價", "計價", "收費", "配額", "營收", "利潤", "毛利", "付費", "變現", "採購", "預算"],
    },
    "infrastructure": {
        "name": "算力與基礎設施",
        "desc": "晶片、雲端、資料中心與推理成本。",
        "keywords": ["算力", "晶片", "雲端", "資料中心", "gpu", "推理成本", "台積電", "半導體", "伺服器", "電力", "奈米", "nvidia", "輝達"],
    },
    "agents": {
        "name": "代理人與工具",
        "desc": "Agent、個人助理與開發工具如何改寫工作流。",
        "keywords": ["agent", "代理", "智慧體", "助理", "工作流", "claude code", "codex", "harness", "自動化", "copilot"],
    },
    "platform": {
        "name": "平台與監管",
        "desc": "平台權力、授權、標準之爭與監管。",
        "keywords": ["平台", "平臺", "授權", "許可權", "權限", "監管", "生態", "標準", "合規", "隱私", "反壟斷", "資料主權", "app store"],
    },
    "open-source": {
        "name": "開源與開發者",
        "desc": "開源模型、開發者生態與軟體產業。",
        "keywords": ["開源", "權重", "開發者", "程式碼", "github", "下載量", "框架", "軟體", "hugging face", "社群"],
    },
    "frontier": {
        "name": "跨界前沿",
        "desc": "科學研究與跨領域技術突破對產業的影響。",
        "keywords": ["論文", "研究", "生物", "農業", "醫療", "材料", "能源", "數學", "密碼學", "神經", "arxiv", "實驗"],
    },
}
DEFAULT_CATEGORY = "ai-business"

# 標籤詞庫：顯示名稱 -> 比對用的別名（小寫）
TAG_LEXICON: Dict[str, List[str]] = {
    "OpenAI": ["openai", "chatgpt", "codex"],
    "Anthropic": ["anthropic", "claude"],
    "Google": ["google", "gemini", "deepmind"],
    "Meta": ["meta "],
    "Microsoft": ["microsoft", "微軟", "copilot"],
    "Apple": ["apple", "蘋果", "ios", "macos"],
    "Nvidia": ["nvidia", "輝達"],
    "台積電": ["台積電", "tsmc"],
    "位元組跳動": ["位元組", "豆包", "抖音"],
    "阿里巴巴": ["阿里", "千問", "釘釘"],
    "騰訊": ["騰訊", "元寶", "微信"],
    "百度": ["百度", "文心"],
    "Hugging Face": ["hugging face", "huggingface"],
    "AI Agent": ["agent", "智慧體", "代理人"],
    "定價權": ["定價權", "計價", "定價"],
    "訂閱與配額": ["訂閱", "配額", "額度"],
    "算力": ["算力", "gpu", "推理成本"],
    "晶片": ["晶片", "半導體", "奈米"],
    "雲端": ["雲端"],
    "開源": ["開源", "開放權重"],
    "授權": ["授權", "許可權"],
    "監管": ["監管", "合規"],
    "資料": ["資料主權", "獨佔資料", "資料授權"],
    "開發工具": ["claude code", "程式碼", "開發者"],
    "個人助理": ["個人助理", "個人智慧體", "助理"],
    "商業模式": ["商業模式", "利潤池", "變現"],
    "驗證": ["驗證", "複核", "評測"],
    "手機": ["手機", "榮耀", "系統許可權"],
    "論文": ["論文", "arxiv"],
}

_CITATION_RE = re.compile(r"\[[⁰¹²³⁴⁵⁶⁷⁸⁹0-9]+\]\([^)]*\)|\[S\d{2}\]")
_ARCHIVE_DATE_RE = re.compile(r"distilled_(\d{4}-\d{2}-\d{2})_(\d{6})\.json$")


def plain_text(markdown: str) -> str:
    """移除引用角注、Markdown 記號，取得純文字。"""
    text = _CITATION_RE.sub("", markdown or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    return text.replace("**", "").replace("__", "")


def extract_title(overview: str) -> str:
    """取出專欄大標題（第一個 `# ` 標題）；沒有就回傳空字串。"""
    for line in (overview or "").splitlines():
        m = re.match(r"^#\s+(.+)$", line.strip())
        if m:
            return plain_text(m.group(1)).strip()
        if line.strip():
            break
    return ""


def classify_category(title: str, body: str = "") -> str:
    """關鍵詞計分：標題命中權重 3，內文每次出現權重 1。"""
    t, b = (title or "").lower(), plain_text(body).lower()
    scores = {}
    for slug, meta in CATEGORIES.items():
        scores[slug] = sum(3 * t.count(k) + b.count(k) for k in meta["keywords"])
    best = max(scores, key=lambda s: scores[s])
    return best if scores[best] > 0 else DEFAULT_CATEGORY


def extract_tags(title: str, body: str = "", limit: int = 5) -> List[str]:
    t, b = (title or "").lower(), plain_text(body).lower()
    scored = Counter()
    for tag, aliases in TAG_LEXICON.items():
        score = sum(4 * t.count(a) + b.count(a) for a in aliases)
        if score > 0:
            scored[tag] = score
    return [tag for tag, _ in scored.most_common(limit)]


def derive_dek(overview: str, max_chars: int = 110) -> str:
    """導讀：取導言段的最後一句（Prompt 規定該句說出核心論點）。"""
    paragraphs = [
        p.strip() for p in re.split(r"\n\s*\n", overview or "")
        if p.strip() and not p.strip().startswith("#")
    ]
    if not paragraphs:
        return ""
    sentences = [s for s in re.split(r"(?<=[。？])", plain_text(paragraphs[0])) if s.strip()]
    dek = sentences[-1].strip() if sentences else plain_text(paragraphs[0])
    if len(dek) < 30 and len(sentences) >= 2:
        dek = sentences[-2].strip() + dek
    return dek if len(dek) <= max_chars else dek[: max_chars - 1].rstrip("，、；：") + "…"


def normalize_topic(raw: Any, overview: str) -> Dict[str, Any]:
    """
    把 LLM 的 topic 欄位整理成 {category, tags, dek}。
    任何欄位缺漏或不合規，就用確定性規則補上，確保網站永遠有完整 metadata。
    """
    raw = raw if isinstance(raw, dict) else {}
    title = extract_title(overview)

    category = str(raw.get("category") or "").strip().lower()
    if category not in CATEGORIES:
        category = classify_category(title, overview)

    tags: List[str] = []
    if isinstance(raw.get("tags"), list):
        for t in raw["tags"]:
            t = re.sub(r"[\[\]#<>\"']", "", str(t)).strip()
            if 1 < len(t) <= 16 and t not in tags:
                tags.append(t)
    if len(tags) < 2:
        for t in extract_tags(title, overview):
            if t not in tags:
                tags.append(t)
    tags = tags[:5]

    dek = plain_text(str(raw.get("dek") or "")).strip()
    if not (20 <= len(dek) <= 140):
        dek = derive_dek(overview)

    return {"category": category, "tags": tags, "dek": dek}


def load_recent_topics(days: int = 7, archive_dir: str = DEFAULT_ARCHIVE_DIR) -> List[Dict[str, str]]:
    """讀取最近 N 期已出刊的主線（每個日期只取最後一版），由新到舊。"""
    latest_by_date: Dict[str, str] = {}
    for path in glob.glob(os.path.join(archive_dir, "distilled_*.json")):
        m = _ARCHIVE_DATE_RE.search(os.path.basename(path))
        if m and path > latest_by_date.get(m.group(1), ""):
            latest_by_date[m.group(1)] = path

    topics: List[Dict[str, str]] = []
    for date in sorted(latest_by_date, reverse=True):
        if len(topics) >= days:
            break
        try:
            with open(latest_by_date[date], "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        overview = data.get("overview", "") if isinstance(data, dict) else ""
        title = extract_title(overview)
        if not title:
            continue
        topic = normalize_topic(data.get("topic"), overview)
        topics.append({"date": date, "title": title, "category": topic["category"]})
    return topics


def format_topic_plan_context(recent: List[Dict[str, str]]) -> str:
    """組成注入 LLM 的選題備忘：列出近期主線與分類分布，要求換角度。"""
    if not recent:
        return ""
    counts = Counter(t["category"] for t in recent)
    fresh = [CATEGORIES[s]["name"] for s in CATEGORIES if counts.get(s, 0) == 0]
    lines = [
        "【選題備忘：近期已出刊的主線】",
        "以下是最近幾期專欄的標題與分類。本期主線必須是不同的論點：",
        "不得只是把同一個結論換一批新聞再寫一次，也不要沿用相同的標題句型。",
    ]
    for t in recent:
        lines.append(f"- {t['date']}｜{CATEGORIES[t['category']]['name']}｜{t['title']}")
    crowded = [f"{CATEGORIES[s]['name']}（{n} 期）" for s, n in counts.most_common() if n >= 3]
    if crowded:
        lines.append(f"近期過度集中的分類：{'、'.join(crowded)}。除非當天材料只支撐這個方向，否則請換一個分類。")
    if fresh:
        lines.append(f"近期沒寫過的分類：{'、'.join(fresh)}。若候選文章中有足夠材料，優先從這些方向選題。")
    lines.append("選題仍須服從事實紀律：材料不足以支撐新角度時，寧可沿用舊分類，也不得硬湊。")
    return "\n".join(lines)


def topic_schema_prompt() -> str:
    """給 LLM 的 topic 欄位說明（接在輸出格式之後）。"""
    options = "、".join(f"{slug}（{meta['name']}）" for slug, meta in CATEGORIES.items())
    return (
        "- topic 是本期的選題結果，供網站分類與導讀使用：\n"
        f"  - category 只能從這些代碼擇一：{options}。\n"
        "  - tags 為 3～5 個標籤，每個 2～8 字，使用正文出現過的公司名、產品名或概念詞。\n"
        "  - dek 為 50～90 字的導讀，一到兩句話說出本期核心論點；不得出現來源代碼、網址或正文沒有的事實。"
    )

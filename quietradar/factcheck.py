"""
審稿層：模型交稿後、出刊前的確定性檢查。不呼叫 LLM。

1. 數字查核：正文與要聞裡的數字，必須能在它引用的原文中找到。
2. 重複論點：標題不得沿用近期已寫濫的句型與關鍵詞。
查到問題時，由編輯台把意見退回模型改一次；改完仍有疑慮就照樣出刊，但在文末如實標示。
"""
import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Set

from topic_planner import extract_title

# 過去期數反覆當成結論使用的抽象詞：不是錯字，但出現在標題代表又寫回同一篇文章
WORN_TERMS = [
    "利潤池", "價值捕獲", "定價權", "驗證層", "編排層", "判斷層", "判斷力", "單位經濟", "護城河", "分水嶺",
    "商品化", "價值鏈", "控制點", "收費點", "計價點",
]
_WHEN_PATTERN = re.compile(r"^當.{4,}[，,]")
_SHIFT_PATTERN = re.compile(r"(流向|移往|移到|轉向|移動|轉移|換到|落到|沉積|取代)")
_NUM_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
_UNIT_RE = re.compile(r"\s*-?(?:thousand|million|billion|trillion|[kmbt]\b|[十百千萬億兆])", re.IGNORECASE)
_CODE_RE = re.compile(r"\[S\d{2,3}\]")


def _digits(num: str) -> str:
    """有效數字：813 億、81.3 billion、81,300,000,000 視為同一個數字，容許單位換算。"""
    return num.replace(",", "").replace(".", "").strip("0")


def _numbers(text: str) -> Set[str]:
    return set(_NUM_RE.findall(text or ""))


def unsupported_numbers(text: str, source_texts: List[str]) -> List[str]:
    """
    回傳在來源中找不到的數字。一位數不查（多半是「2 件事」這類敘述，查了只會誤報）。

    有效數字相同即視為同一個數字；但 10、500 這類只有一位有效數字的太容易撞號，
    必須數值相同，或來源中該數字後面確實帶著單位（1 billion → 10 億）。
    """
    known_digits, known_values, scaled = set(), set(), set()
    for s in source_texts:
        for m in _NUM_RE.finditer(s or ""):
            known_digits.add(_digits(m[0]))
            known_values.add(float(m[0].replace(",", "")))
            if _UNIT_RE.match(s, m.end()):
                scaled.add(_digits(m[0]))
    out = []
    for n in sorted(_numbers(text), key=text.find):
        plain, digits = n.replace(",", ""), _digits(n)
        if len(plain.replace(".", "")) < 2 or not digits:
            continue
        ok = digits in known_digits if len(digits) > 1 else (float(plain) in known_values or digits in scaled)
        if not ok:
            out.append(n)
    return out


def check_overview_numbers(overview: str, texts: Dict[str, str]) -> List[str]:
    """逐段檢查：段落裡的數字要能在該段引用的來源中找到；整段沒有引用時，對照全文引用過的來源。"""
    cited_all = [texts[c] for c in {m[1:-1] for m in _CODE_RE.findall(overview)} if c in texts]
    out: List[str] = []
    for para in re.split(r"\n\s*\n", overview or ""):
        codes = {m[1:-1] for m in _CODE_RE.findall(para)}
        sources = [texts[c] for c in codes if c in texts] or cited_all
        for n in unsupported_numbers(_CODE_RE.sub("", para), sources):
            if n not in out:
                out.append(n)
    return out


def title_objections(title: str, recent_titles: List[str]) -> List[str]:
    """標題與近期幾期是否又是同一種寫法。"""
    if not title or not recent_titles:
        return []
    out = []
    worn = [t for t in WORN_TERMS if t in title and any(t in r for r in recent_titles)]
    if worn:
        out.append(f"標題又用了近期寫過的結論詞「{'、'.join(worn)}」，請改寫成本期事件本身的具體判斷。")
    if _WHEN_PATTERN.match(title) and sum(bool(_WHEN_PATTERN.match(r)) for r in recent_titles) >= 2:
        out.append("標題又是「當……，……」句型，近期已多次使用，請換句型。")
    elif _SHIFT_PATTERN.search(title) and sum(bool(_SHIFT_PATTERN.search(r)) for r in recent_titles) >= 2:
        out.append("標題又是「價值從甲移往乙」的說法，近期已多次使用，請直接說出這次發生了什麼、造成什麼結果。")
    near = next((r for r in recent_titles if SequenceMatcher(None, title, r).ratio() >= 0.6), None)
    if near:
        out.append(f"標題與近期的〈{near}〉幾乎相同，請換一個論點。")
    return out


def review_draft(draft: Dict[str, Any], texts: Dict[str, str], recent_titles: List[str]) -> Dict[str, List[str]]:
    """回傳 {numbers: 查無出處的數字, title: 標題意見}；兩者皆空代表通過。"""
    overview = draft.get("overview", "")
    numbers = check_overview_numbers(overview, texts)
    for brief in draft.get("briefs") or []:
        if not isinstance(brief, dict):
            continue
        sources = [texts[s] for s in brief.get("source_ids") or [] if s in texts]
        body = " ".join(str(brief.get(k) or "") for k in ("headline", "what", "why"))
        numbers += [n for n in unsupported_numbers(body, sources) if n not in numbers]
    return {"numbers": numbers, "title": title_objections(extract_title(overview), recent_titles)}


def revision_request(review: Dict[str, List[str]]) -> str:
    """把審稿意見寫成退稿說明；沒有意見時回傳空字串。"""
    lines = list(review["title"])
    if review["numbers"]:
        lines.append(f"以下數字在你引用的來源裡找不到：{'、'.join(review['numbers'][:12])}。"
                     "請改用來源中的原始數字；若來源沒有，就刪掉那個數字與依賴它的推論。")
    if not lines:
        return ""
    return ("這份稿子有以下問題，請修正後重新輸出完整的 JSON 物件（格式與欄位不變）：\n"
            + "\n".join(f"{i}. {x}" for i, x in enumerate(lines, 1)))

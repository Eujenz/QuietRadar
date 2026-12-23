"""今日要聞：模型寫敘述，佐證強度與來源連結一律由程式填入。"""
from typing import Any, Dict, List

from quietradar.editor import strip_source_codes
from quietradar.factcheck import unsupported_numbers
from quietradar.stories import Story, evidence_line
from quietradar.text import polish

MAX_BRIEFS = 5


def story_briefing(stories: List[Story], candidate_map: Dict[str, Any]) -> str:
    """給模型看的事件清單：哪些文章屬於同一事件、佐證有多強。"""
    by_url: Dict[str, str] = {c["canonical_url"]: sid for sid, c in candidate_map.items()}
    lines = ["【事件清單（由程式聚合，依重要性排序）】",
             "每個事件列出佐證強度與可引用的來源代碼。佐證強度是客觀計數，不得自行更改或誇大。"]
    for s in stories:
        codes = [by_url[a["url"]] for a in s.selected if a["url"] in by_url]
        if codes:
            cross = "｜跨界" if s.is_serendipity else ""
            lines.append(f"- {s.story_id}｜{'、'.join(codes)}｜{evidence_line(s.evidence())}{cross}｜{s.title}")
    return "\n".join(lines)


def build_briefs(raw: Any, stories: List[Story], candidate_map: Dict[str, Any], texts: Dict[str, str],
                 limit: int = MAX_BRIEFS) -> List[Dict[str, Any]]:
    """驗證模型寫的要聞並補上佐證。事件不存在、來源不屬於候選清單或沒有內容的，直接丟棄。"""
    by_id = {s.story_id: s for s in stories}
    out, seen = [], set()
    for entry in raw if isinstance(raw, list) else []:
        if not isinstance(entry, dict):
            continue
        story = by_id.get(str(entry.get("story_id", "")).strip())
        headline, what = (polish(strip_source_codes(str(entry.get(k) or ""))).strip() for k in ("headline", "what"))
        if not story or story.story_id in seen or not headline or not what:
            continue
        urls = {a["url"] for a in story.selected}
        ids = [i for i in dict.fromkeys(entry.get("source_ids") or [])
               if i in candidate_map and candidate_map[i]["canonical_url"] in urls]
        if not ids:  # 模型漏填或填錯時，改用該事件自己的來源，不採信跨事件的引用
            ids = [i for i, c in candidate_map.items() if c["canonical_url"] in urls]
        why, unknown = (polish(strip_source_codes(str(entry.get(k) or ""))).strip() for k in ("why", "unknown"))
        seen.add(story.story_id)
        out.append({
            "story_id": story.story_id,
            "headline": headline,
            "what": what,
            "why": why,
            "unknown": unknown,
            "evidence": story.evidence(),
            "evidence_text": evidence_line(story.evidence()),
            "unverified_numbers": unsupported_numbers(f"{headline} {what} {why}", [texts.get(i, "") for i in ids]),
            "sources": [{"source_id": i, "title": candidate_map[i]["title"],
                         "url": candidate_map[i]["canonical_url"],
                         "source_name": candidate_map[i]["source_name"]} for i in ids],
        })
        if len(out) >= limit:
            break
    order = {s.story_id: n for n, s in enumerate(stories)}
    out.sort(key=lambda b: order[b["story_id"]])
    return out

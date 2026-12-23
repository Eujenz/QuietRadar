"""電子報渲染：同一份 Markdown 供存檔、網站控制台與 Bark 推播共用。"""
import logging
import os
import re
from typing import Any, Dict, List, Optional

from quietradar.text import get_taipei_now, sanitize_taiwan_terms

logger = logging.getLogger("QuietRadar")


def to_superscript_citations(text: str, style: str = "A") -> str:
    """
    將 Markdown 正文中的注釋連結 [[1]](url) 或 [1](url) 自動轉為精緻的右上角小標。
    - 'A': [¹](url) - 純右上角上標數字（論文經典風，最簡潔）
    - 'B': [⁽¹⁾](url) - 右上角上標帶小括號
    - 'C': [[¹]](url) - 方括號內置上標
    """
    superscript_map = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
    digit_map = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")

    def repl(match):
        raw_num = match.group(1).translate(digit_map)
        url = match.group(2)
        sup_num = raw_num.translate(superscript_map)
        if style == "A":
            return f"[{sup_num}]({url})"
        elif style == "B":
            return f"[⁽{sup_num}⁾]({url})"
        else:
            return f"[[{sup_num}]]({url})"

    return re.sub(r'\[+([0-9⁰¹²³⁴⁵⁶⁷⁸⁹]+)\]+\((https?://[^\)]+)\)', repl, text)

def _link(title: str, url: str) -> str:
    text = re.sub(r"\s+", " ", (title or "").replace("[", "［").replace("]", "］")).strip()
    return f"[{text}]({url})" if url else text


def briefs_block(briefs: Optional[List[Dict[str, Any]]]) -> List[str]:
    if not briefs:
        return []
    lines = ["## 今日要聞"]
    for b in briefs:
        lines += ["", f"### {b['headline']}", "", b["what"]]
        if b.get("why"):
            lines += ["", f"**為什麼重要**：{b['why']}"]
        if b.get("unknown"):
            lines += ["", f"**還不確定**：{b['unknown']}"]
        links = "、".join(_link(s["source_name"], s["url"]) for s in b.get("sources", []))
        lines += ["", f"{b.get('evidence_text', '')}｜來源：{links}"]
        if b.get("unverified_numbers"):
            lines.append(f"（查核提示：{'、'.join(b['unverified_numbers'])} 未能在來源中比對到，請以原文為準）")
    return lines


def radar_change(row: Dict[str, Any]) -> str:
    """升降溫的一句話說明；基準不足時只說聲量。"""
    if row.get("baseline") is None:
        return f"今日 {row['count']} 則"
    return f"今日 {row['count']} 則，近期平均 {row['baseline']:g} 則"


def radar_block(radar: Optional[Dict[str, Any]]) -> List[str]:
    rows = (radar or {}).get("topics") or []
    if not rows:
        return []
    lines = ["## 趨勢雷達", ""]
    if radar.get("ready"):
        lines.append(f"與過去 {radar['baseline_days']} 次紀錄相比，依總量校正：")
    else:
        lines.append(f"基準資料累積中（{radar.get('baseline_days', 0)}/3 天），先列出今日聲量，還不判斷升降：")
    lines.append("")
    for r in rows:
        label = f"{r['state']}｜" if radar.get("ready") else ""
        top = f"。代表事件：{r['top']}" if r.get("top") and r.get("state") != "降溫" else ""
        lines.append(f"- **{label}{r['topic']}**：{radar_change(r)}{top}")
    return lines


def gap_block(gap: Optional[List[Dict[str, Any]]]) -> List[str]:
    if not gap:
        return []
    lines = ["## 熱榜溫差", "", "大眾正在討論、但本刊精選來源還沒報導的話題。只列標題，未經查證：", ""]
    return lines + [f"- {_link(g['title'], g.get('url', ''))} · {'、'.join(g['platforms'][:3])}" for g in gap]


def coverage_block(cov: Optional[Dict[str, Any]]) -> List[str]:
    """資料透明度：這期看了多少、漏了哪些、哪些數字沒查到。"""
    if not cov:
        return []
    text = (f"本期掃描 {cov.get('articles_scanned', 0)} 篇文章、{cov.get('hot_items_scanned', 0)} 則熱榜條目，"
            f"來源連線 {cov.get('sources_ok', 0)}/{cov.get('sources_tried', 0)}。")
    if cov.get("failed_sources"):
        text += f"未取得：{'、'.join(cov['failed_sources'])}。"
    if cov.get("unverified_numbers"):
        text += f"專欄中的 {'、'.join(cov['unverified_numbers'])} 未能在引用來源中比對到，請以原文為準。"
    return ["", "---", "", "**資料透明度**", "", text, ""]


def render_issue(data: Dict[str, Any], template: Optional[Dict[str, Any]] = None) -> str:
    """由存檔的 distilled JSON 重新渲染整期電子報（控制台換版型、測試推播時使用）。"""
    return format_newsletter_markdown(
        data.get("items", []), template=template, overview=data.get("overview", ""), now_str=data.get("time"),
        further_reading=data.get("further_reading"), issue=data)


def format_newsletter_markdown(
    items: List[Dict[str, Any]],
    template: Optional[Dict[str, Any]] = None,
    overview: str = "",
    signals: Optional[List[Dict[str, Any]]] = None,
    now_str: Optional[str] = None,
    further_reading: Optional[List[Dict[str, Any]]] = None,
    issue: Optional[Dict[str, Any]] = None
) -> str:
    """
    統一生成電子報 Markdown 內容，供本地檔案存檔 (latest_newsletter.md) 與 Bark 推播共用，確保格式 100% 一致。
    issue 是 distilled JSON：提供時會加上今日要聞、趨勢雷達、熱榜溫差與資料透明度；舊存檔沒有這些欄位，會自然略過。
    """
    issue = issue or {}
    if not now_str:
        now_str = get_taipei_now().strftime("%Y-%m-%d %H:%M")
    tpl = template or {}
    
    header_tpl = tpl.get("header", "# ⚡ QuietRadar 降噪科技電子報\n> 出刊時間：{time} | 本期精選：{count} 則\n---")
    overview_tpl = tpl.get("overview", "💡 【今日觀點】\n\n{overview}\n\n---")
    group_tpl = tpl.get("group_header", "## 📰 【{source}】({count} 則)")
    item_tpl = tpl.get("item_format", "{index}. [{title}]({url})")
    footer_tpl = tpl.get("footer", "---")

    header_text = header_tpl.replace("{time}", now_str).replace("{count}", str(len(items))).strip()
    lines = [header_text, ""]

    if overview and overview_tpl.strip():
        # 防禦性清理：確保 overview 替換後，分隔線 --- 前方必有空行，避免 Markdown Setext Heading 語法將前一行/整段文字誤判為 <h2> 粗體大標題
        cleaned_overview = sanitize_taiwan_terms(overview.strip())
        # 自動將注釋標籤轉為右上角小標
        citation_style = tpl.get("citation_style", "A")
        cleaned_overview = to_superscript_citations(cleaned_overview, style=citation_style)
        overview_text = overview_tpl.replace("{overview}", cleaned_overview).strip()
        overview_text = re.sub(r'([^\n])\n---', r'\1\n\n---', overview_text)
        lines.append(overview_text)
        lines.append("")

    for block in (briefs_block(issue.get("briefs")), radar_block(issue.get("radar")),
                  gap_block(issue.get("attention_gap"))):
        if block:
            lines += block + ["", "---", ""]

    # 延伸閱讀：沒寫進專欄、但仍值得點開的文章
    if further_reading:
        lines.append("## 今日其他值得一讀")
        lines.append("")
        for fr in further_reading:
            fr_title = sanitize_taiwan_terms(fr.get("title", "").strip())
            fr_title = re.sub(r'^✨\s*', '', fr_title)
            fr_src = sanitize_taiwan_terms(fr.get("source_name", "").strip())
            fr_note = sanitize_taiwan_terms(fr.get("note", "").strip())
            fr_url = fr.get("original_url", "").strip()
            head = f"[{fr_title}]({fr_url})" if fr_url else fr_title
            if fr_src:
                head = f"{head} · {fr_src}"
            lines.append(f"- {head}")
            if fr_note:
                lines.append(f"  {fr_note}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # 3A 交付層：優雅渲染結構化 Signal 清單 (若當期無訊號則乾淨略過，不產生破版空標題)
    if signals:
        lines.append("## 🎯 【今日情報訊號】")
        lines.append("")
        for idx, sig in enumerate(signals, 1):
            s_title = sanitize_taiwan_terms(sig.get("title", "").strip())
            s_novelty = sig.get("novelty", "NEW").strip().upper()
            s_summary = sanitize_taiwan_terms(sig.get("summary", "").strip())
            s_why = sanitize_taiwan_terms(sig.get("why_it_matters", "").strip())
            s_asset = sanitize_taiwan_terms(sig.get("asset_potential", "").strip())
            s_interpretation = sanitize_taiwan_terms(sig.get("interpretation", "").strip())
            s_unknowns = sanitize_taiwan_terms(sig.get("unknowns", "").strip())
            s_sources = sig.get("sources", [])

            lines.append(f"### {idx}. [{s_novelty}] {s_title}")
            lines.append(f"- **實質事實**：{s_summary}")
            lines.append(f"- **商業價值**：{s_why}")
            if s_asset:
                lines.append(f"- **資產累積**：{s_asset}")
            if s_interpretation:
                lines.append(f"- **戰略推演**：{s_interpretation}")
            if s_unknowns:
                lines.append(f"- **盲區疑問**：{s_unknowns}")
            if s_sources:
                src_links = []
                for src in s_sources:
                    src_name = sanitize_taiwan_terms(src.get("source_name", "來源").strip())
                    src_title = sanitize_taiwan_terms(src.get("title", "").strip())
                    src_url = src.get("canonical_url", "").strip()
                    if src_url:
                        src_links.append(f"[{src_name}: {src_title}]({src_url})")
                    else:
                        src_links.append(f"{src_name}: {src_title}")
                lines.append(f"- **佐證來源**：{'、'.join(src_links)}")
            lines.append("")
        lines.append("---")
        lines.append("")

    if issue.get("briefs") and items:
        lines += ["## 專欄參考來源", ""]

    # 判斷是否具備文內引用序號（若有 overview 且包含論文式注釋）
    # 依序渲染 1..N 項條目，保持 100% 論文式嚴格對齊
    has_citations = bool(overview and re.search(r'\[+([0-9⁰¹²³⁴⁵⁶⁷⁸⁹]+)\]+\(https?://', overview))
    
    if has_citations:
        global_idx = 1
        for item in items:
            title = sanitize_taiwan_terms(item.get("title", "").strip())
            url = item.get("original_url", "").strip()
            source_name = sanitize_taiwan_terms(item.get("source_name", "精選情報").strip())
            # 徹底移除 [跨界靈感]、[跨界漫遊] 等贅字，純粹保留 EMOJI ✨
            title = re.sub(r'\[跨界[^\]]*\]\s*', '', title).strip()
            if item.get("is_serendipity"):
                if not title.startswith("✨"):
                    title = f"✨ {title}"
            else:
                title = re.sub(r'^✨\s*', '', title).strip()

            item_text = item_tpl.replace("{index}", str(global_idx)).replace("{title}", title).replace("{url}", url)
            if "{source}" in item_tpl:
                item_text = item_text.replace("{source}", source_name)
            elif source_name:
                item_text = f"{item_text} · {source_name}"

            # 移除無效 html <br> 標籤，純粹使用 Markdown 標準換行語法
            item_text = re.sub(r'<\s*br\s*/?\s*>', '', item_text).strip()
            lines.append(f"{item_text}")
            lines.append("")
            global_idx += 1
    else:
        # 無引用或無觀點時，依來源分組呈現
        grouped_by_source: Dict[str, List[Dict[str, Any]]] = {}
        for item in items:
            src = sanitize_taiwan_terms(item.get("source_name", "精選情報"))
            grouped_by_source.setdefault(src, []).append(item)

        global_idx = 1
        for source_name, source_items in grouped_by_source.items():
            grp_text = group_tpl.replace("{source}", source_name).replace("{count}", str(len(source_items))).strip()
            lines.append(grp_text)
            lines.append("")
            for item in source_items:
                title = sanitize_taiwan_terms(item.get("title", "").strip())
                url = item.get("original_url", "").strip()
                title = re.sub(r'\[跨界[^\]]*\]\s*', '', title).strip()
                if item.get("is_serendipity"):
                    if not title.startswith("✨"):
                        title = f"✨ {title}"
                else:
                    title = re.sub(r'^✨\s*', '', title).strip()
                item_text = item_tpl.replace("{index}", str(global_idx)).replace("{title}", title).replace("{url}", url).replace("{source}", source_name).strip()
                item_text = re.sub(r'<\s*br\s*/?\s*>', '', item_text).strip()
                lines.append(f"{item_text}  ")
                lines.append("")
                global_idx += 1

    lines += coverage_block(issue.get("coverage"))

    if footer_tpl.strip():
        lines.append(footer_tpl.replace("{time}", now_str).replace("{count}", str(len(items))).strip())
    
    full_markdown = "\n".join(lines).strip()
    # 全域防禦：再次確保任何 --- 或 === 分隔線前方皆有空行隔離，並執行最終字典級在地化洗滌
    full_markdown = re.sub(r'([^\n])\n(---|===)', r'\1\n\n\2', full_markdown)
    full_markdown = sanitize_taiwan_terms(full_markdown)
    return full_markdown


def generate_newsletter_file(
    items: List[Dict[str, Any]],
    filepath: str = "latest_newsletter.md",
    template: Optional[Dict[str, Any]] = None,
    overview: str = "",
    signals: Optional[List[Dict[str, Any]]] = None,
    archive: bool = True,
    further_reading: Optional[List[Dict[str, Any]]] = None,
    issue: Optional[Dict[str, Any]] = None
) -> str:
    content = format_newsletter_markdown(items, template=template, overview=overview, signals=signals,
                                         further_reading=further_reading, issue=issue)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    logger.info(f"📄 已成功生成最新電子報檔案: {filepath}")

    if archive:
        # 資產封存機制 (Archive Asset)：
        # 每一期產出的電子報都是寶貴的智力資產，自動按時間戳封存至 data/archive/
        try:
            archive_dir = os.path.join("data", "archive")
            os.makedirs(archive_dir, exist_ok=True)
            ts_now = get_taipei_now().strftime("%Y-%m-%d_%H%M%S")
            archive_path = os.path.join(archive_dir, f"newsletter_{ts_now}.md")
            with open(archive_path, "w", encoding="utf-8") as af:
                af.write(content)
            logger.info(f"📦 已將本期電子報作為資產封存至: {archive_path}")
        except Exception as e:
            logger.warning(f"⚠️ 封存電子報至 data/archive 失敗: {e}")

    return content

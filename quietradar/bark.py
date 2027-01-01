"""Bark 推播：UTF-8 位元組安全分頁、倒序發送、多裝置。"""
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from quietradar.newsletter import format_newsletter_markdown
from quietradar.text import get_taipei_now

logger = logging.getLogger("QuietRadar")


# QuietRadar 應用層保守安全上限 (UTF-8 位元組，確保遠低於 Apple APNs 4KB / 4096-byte 負載限制)
DEFAULT_BARK_CHUNK_CEILING = 2400


def chunk_markdown_lossless(content: str, max_chunk_bytes: int = DEFAULT_BARK_CHUNK_CEILING) -> List[str]:
    """
    通用、嚴格保證每段都不超過 max_chunk_bytes 的確定性無失真分段器。

    切分優先級：
    1. UTF-8 byte safety (由 Python str 字元切片與 UTF-8 位元組檢查保證，絕無 UnicodeDecodeError)
    2. 無失真 (Lossless: "".join(chunks) == content)
    3. 優先避免切斷 Markdown link [title](url)
    4. 段落邊界 (\\n\\n)
    5. 換行邊界 (\\n)
    6. 句子標點邊界 (。、！、？、；)
    7. 硬位元組邊界作為最終安全墊（絕不丟棄字符）
    """
    if not content:
        return []

    def get_bytes(s: str) -> int:
        return len(s.encode("utf-8"))

    if get_bytes(content) <= max_chunk_bytes:
        return [content]

    # 預先尋找所有 Markdown link 的區間 [start, end)
    link_pattern = re.compile(r'\[[^\]]+\]\([^\)]+\)')
    link_spans = [m.span() for m in link_pattern.finditer(content)]

    def is_inside_link(idx: int) -> Optional[Tuple[int, int]]:
        for start, end in link_spans:
            if start < idx < end:
                return (start, end)
        return None

    chunks = []
    pos = 0
    total_len = len(content)

    while pos < total_len:
        # 若剩餘所有內容已小於等於 max_chunk_bytes，直接作為最後一個 chunk
        rem_bytes = get_bytes(content[pos:])
        if rem_bytes <= max_chunk_bytes:
            chunks.append(content[pos:])
            break

        # 1. 透過二分搜尋找到在 content[pos:] 中，位元組數 <= max_chunk_bytes 的最大字元數
        low = 1
        high = total_len - pos
        max_char_idx = low
        while low <= high:
            mid = (low + high) // 2
            if get_bytes(content[pos:pos + mid]) <= max_chunk_bytes:
                max_char_idx = mid
                low = mid + 1
            else:
                high = mid - 1

        hard_cut = pos + max_char_idx
        # 門檻：至少前進 20% 的字元數，避免在極早的位置斷開產生碎片
        min_advance = max(1, int(max_char_idx * 0.2))

        # 2. 尋找最佳語義切分點
        chosen_cut = None

        # 2a. 段落邊界 (\n\n)
        p_para = content.rfind("\n\n", pos + min_advance, hard_cut)
        if p_para != -1:
            chosen_cut = p_para + 2
        else:
            # 2b. 單換行邊界 (\n)
            p_nl = content.rfind("\n", pos + min_advance, hard_cut)
            if p_nl != -1:
                chosen_cut = p_nl + 1
            else:
                # 2c. 句子標點邊界
                best_punc = -1
                punc_len = 0
                for punc in ["。", "！", "？", "；\n", "；"]:
                    p_punc = content.rfind(punc, pos + min_advance, hard_cut)
                    if p_punc > best_punc:
                        best_punc = p_punc
                        punc_len = len(punc)
                if best_punc != -1:
                    chosen_cut = best_punc + punc_len

        # 若找到語義切分點，檢查是否剛好落在 Markdown link 內部
        if chosen_cut is not None:
            span = is_inside_link(chosen_cut)
            if span:
                l_start, l_end = span
                if l_start > pos:
                    chosen_cut = l_start
                else:
                    chosen_cut = None

        # 3. 若無合適語義切分點，使用 hard_cut，但檢查 Markdown link 保護
        if chosen_cut is None:
            span = is_inside_link(hard_cut)
            if span:
                l_start, l_end = span
                if l_start > pos:
                    chosen_cut = l_start
                else:
                    chosen_cut = hard_cut
            else:
                chosen_cut = hard_cut

        # 4. 防禦性確保必須有所進展
        if chosen_cut <= pos:
            chosen_cut = hard_cut

        chunks.append(content[pos:chosen_cut])
        pos = chosen_cut

    return chunks


def split_markdown_for_bark(content: str, max_chunk_bytes: int = DEFAULT_BARK_CHUNK_CEILING) -> List[Dict[str, Any]]:
    """
    將超長 Markdown 電子報依據 UTF-8 位元組大小（以 DEFAULT_BARK_CHUNK_CEILING 為保守安全上限）
    安全拆分為多個推播批次。
    回傳清單，每個元素包含：
    {
        "page": int,
        "total": int,
        "is_first": bool,
        "type": "overview" | "continuation" | "sources" | "full",
        "markdown": str
    }
    """
    if not content or not content.strip():
        return [{"page": 1, "total": 1, "is_first": True, "type": "full", "markdown": ""}]

    raw_chunks = chunk_markdown_lossless(content, max_chunk_bytes=max_chunk_bytes)
    total_count = len(raw_chunks)

    result = []
    for i, c in enumerate(raw_chunks):
        is_first = (i == 0)
        if total_count == 1:
            c_type = "full"
        elif is_first:
            c_type = "overview"
        elif "## 📰" in c or re.search(r'\n(?:\[1\]|1\.)\s*\[', c):
            c_type = "sources"
        else:
            c_type = "continuation"

        result.append({
            "page": i + 1,
            "total": total_count,
            "is_first": is_first,
            "type": c_type,
            "markdown": c
        })

    return result


class SimpleBarkNotifier:
    def __init__(self):
        self.server_url = os.getenv("BARK_SERVER_URL", "https://api.day.app").rstrip("/")
        raw_keys = os.getenv("BARK_DEVICE_KEY", "")
        # 支援多組 Key：以逗號 (,)、分號 (;)、換行 (\n) 或空格分隔
        self.device_keys = [
            k.strip() for k in re.split(r'[,;\s]+', raw_keys)
            if k.strip() and k.strip() != "your_bark_key_here"
        ]
        self.device_key = self.device_keys[0] if self.device_keys else ""

    def send_digest(self, items: List[Dict[str, Any]], template: Optional[Dict[str, Any]] = None, overview: str = "", signals: Optional[List[Dict[str, Any]]] = None, full_markdown: Optional[str] = None) -> bool:
        if not self.device_keys:
            logger.warning("⚠️ 未配置有效的 BARK_DEVICE_KEY，跳過手機推播")
            return True

        if not items:
            logger.info("ℹ️ 無精選文章，不觸發推播")
            return True

        # 若未直接傳入已格式化的 full_markdown，則調用統一格式化函式生成
        body_markdown = full_markdown or format_newsletter_markdown(items, template=template, overview=overview, signals=signals)
        chunks = split_markdown_for_bark(body_markdown, max_chunk_bytes=DEFAULT_BARK_CHUNK_CEILING)

        now_str = get_taipei_now().strftime("%Y-%m-%d %H:%M")
        overall_success = True

        # 1. 取得由 GUI 輸出結構框架 (output_template) 定義的各段推播標題模板
        tpl = template or {}
        header_raw = tpl.get("header", "# QuietRadar 商業科技晨訊\n")
        header_first_line = re.sub(r'^[#>\s]+', '', header_raw.strip().split("\n")[0]).strip()
        default_title = header_first_line if (header_first_line and not header_first_line.startswith("出刊時間")) else "QuietRadar 商業科技晨訊"

        bark_title_fmt = (tpl.get("bark_title") or "QuietRadar 商業科技晨訊 ({page}/{total})").strip()
        bark_continue_fmt = (tpl.get("bark_continuation_title") or "QuietRadar 商業科技晨訊 (續 {page}/{total})").strip()
        bark_sources_fmt = (tpl.get("bark_sources_title") or "QuietRadar 原始文獻與參考出處 ({page}/{total})").strip()

        def render_bark_title(fmt: str, p: int, tot: int) -> str:
            if not fmt:
                return ""
            res = fmt.replace("{title}", default_title)
            res = res.replace("{page}", str(p))
            res = res.replace("{total}", str(tot))
            res = res.replace("{count}", str(len(items)))
            res = res.replace("{time}", now_str)
            if tot == 1:
                res = re.sub(r'\s*[\(\[]1/1[\)\]]', '', res).strip()
            return res.strip()

        # 2. 若為多段推播，採用倒序推送（例如 4 -> 3 -> 2 -> 1）
        push_queue = list(reversed(chunks)) if len(chunks) > 1 else chunks

        # 3. 支援推送至多台 Bark 裝置（依序個別完整倒序推送，避免訊息交錯亂序）
        total_devices = len(self.device_keys)
        logger.info(f"📱 準備向 {total_devices} 台 Bark 裝置發送推播...")

        for d_idx, d_key in enumerate(self.device_keys):
            masked_key = d_key[:4] + "..." + d_key[-4:] if len(d_key) > 8 else "***"
            logger.info(f"📲 [裝置 {d_idx + 1}/{total_devices}] 開始推播至 ({masked_key})...")

            for idx, chunk_info in enumerate(push_queue):
                page = chunk_info["page"]
                total = chunk_info["total"]
                c_type = chunk_info["type"]
                c_md = chunk_info["markdown"]

                if total == 1:
                    title = render_bark_title(bark_title_fmt, 1, 1)
                elif chunk_info["is_first"]:
                    title = render_bark_title(bark_title_fmt, page, total)
                elif c_type == "sources":
                    title = render_bark_title(bark_sources_fmt, page, total)
                else:
                    title = render_bark_title(bark_continue_fmt, page, total)

                # 行動端排版呼吸感優化：確保段落、標題、引用與分隔線間具備適當雙換行，避免 iOS 通知文字擠壓
                c_md_payload = c_md.strip()
                c_md_payload = re.sub(r'([^\n])\n(#{1,6}\s)', r'\1\n\n\2', c_md_payload)
                c_md_payload = re.sub(r'(#{1,6}\s[^\n]+)\n([^\n])', r'\1\n\n\2', c_md_payload)
                c_md_payload = re.sub(r'([^\n>])\n(>)', r'\1\n\n\2', c_md_payload)
                c_md_payload = re.sub(r'(>[^\n]+)\n([^>\n])', r'\1\n\n\2', c_md_payload)
                c_md_payload = re.sub(r'([^\n])\n(---|\*\*\*)', r'\1\n\n\2', c_md_payload)
                c_md_payload = re.sub(r'(---|\*\*\*)\n([^\n])', r'\1\n\n\2', c_md_payload)
                c_md_payload = re.sub(r'([。！？])\n([^\n\s\-*#>\d])', r'\1\n\n\2', c_md_payload)
                c_md_payload = re.sub(r'\n{3,}', '\n\n', c_md_payload).strip()

                payload = {
                    "markdown": c_md_payload,
                    "group": "QuietRadar",
                    "icon": "https://cdn-icons-png.flaticon.com/512/3208/3208726.png",
                    "sound": "calypso",
                    "isArchive": "1",
                    "device_key": d_key
                }

                if title:
                    payload["title"] = title
                    if chunk_info["is_first"]:
                        payload["body"] = f"出刊時間：{now_str} ｜ 本期精選 {len(items)} 則情報"
                    elif c_type == "sources":
                        payload["body"] = f"共 {len(items)} 則精選引用來源"
                    else:
                        payload["body"] = f"第 {page}/{total} 頁"

                try:
                    with httpx.Client(timeout=15.0) as client:
                        resp = client.post(f"{self.server_url}/push", json=payload)
                        if resp.status_code == 200:
                            lbl = f"標題: {title}" if title else f"第 {page}/{total} 頁 (無標題，純正文)"
                            logger.info(f"📱 [{masked_key}] 推播成功！[{lbl}]")
                        else:
                            logger.error(f"❌ [{masked_key}] 推播失敗: {resp.status_code} - {resp.text}")
                            overall_success = False
                except Exception as e:
                    logger.error(f"❌ [{masked_key}] 連線異常: {e}")
                    overall_success = False

                if len(push_queue) > 1 and idx < len(push_queue) - 1:
                    time.sleep(0.8)  # 多批次推送微幅間隔，確保手機通知時間戳嚴格井然

        return overall_success

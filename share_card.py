"""社群分享卡（og:image）產生器。

社群平台不接受 SVG 當 og:image，所以每篇文章另外用 Pillow 畫一張 1200x630 的 PNG。
這個模組自成一體：沒有 Pillow、找不到中日韓字型或任何步驟失敗時，
render_share_card 只會記一筆警告並回傳 False，不會讓整個建站流程中斷。
"""

from __future__ import annotations

import glob
import hashlib
import logging
import os
import random
from typing import Callable, List, Optional, Sequence, Tuple

logger = logging.getLogger("QuietRadarSite")

CARD_WIDTH = 1200
CARD_HEIGHT = 630
MARGIN = 80
MAX_TITLE_LINES = 4
TITLE_SIZES: Tuple[int, ...] = (64, 60, 56, 52, 48, 44)
ELLIPSIS = "…"
LINE_SPACING = 1.34

# 依序嘗試：粗體優先，其次一般字重。
FONT_CANDIDATES: Tuple[str, ...] = (
    # Linux：apt fonts-noto-cjk
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKtc-Bold.otf",
    "/usr/share/fonts/opentype/noto/NotoSansCJKtc-Regular.otf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansTC-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTC-Regular.ttf",
    # Fedora / Arch
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    # Linux：文泉驛
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/wenquanyi/wqy-zenhei/wqy-zenhei.ttc",
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/Library/Fonts/NotoSansCJK-Bold.ttc",
    "/Library/Fonts/NotoSansTC-Bold.otf",
    # Windows
    "C:/Windows/Fonts/msjhbd.ttc",
    "C:/Windows/Fonts/msjh.ttc",
    "C:/Windows/Fonts/msjh.ttf",
    "C:/Windows/Fonts/mingliu.ttc",
)

FONT_GLOBS: Tuple[str, ...] = (
    "/usr/share/fonts/**/*CJK*Bold*.tt[cf]",
    "/usr/share/fonts/**/*CJK*Bold*.otf",
    "/usr/share/fonts/**/*CJK*.tt[cf]",
    "/usr/share/fonts/**/*CJK*.otf",
    "/usr/share/fonts/**/*Noto*TC*Bold*.[ot]tf",
    "/usr/share/fonts/**/*Noto*TC*.[ot]tf",
)

# 不能出現在行首的標點（收尾類），以及不能留在行尾的標點（開頭類）。
NO_LINE_START = set("，。、？！：；）」』】》〉〕…—·‧,.!?:;)]}%”’")
NO_LINE_END = set("（「『【《〈〔([{“‘")
_BOLD_HINTS = ("bold", "heavy", "black", "semibold", "medium", "msjhbd")


def find_cjk_font() -> Optional[str]:
    """回傳可用的中日韓字型路徑；環境變數 SITE_FONT_PATH 優先。找不到就回傳 None。"""
    env_path = os.environ.get("SITE_FONT_PATH", "").strip()
    if env_path and os.path.isfile(env_path):
        return env_path
    for path in FONT_CANDIDATES:
        if os.path.isfile(path):
            return path
    for pattern in FONT_GLOBS:
        try:
            matches = sorted(glob.glob(pattern, recursive=True))
        except OSError:
            matches = []
        for path in matches:
            if os.path.isfile(path):
                return path
    return None


# ---------- 文字斷行 ----------

def _is_word_char(ch: str) -> bool:
    """ASCII 英數與常見連接符號視為同一個單字，不在中間斷行。"""
    return ch.isascii() and (ch.isalnum() or ch in "-_.'+#&/@$%")


def _tokenize(text: str) -> List[str]:
    """拆成不可分割的單位：ASCII 單字、單一中日韓字元、空白；標點黏在相鄰的字上。"""
    raw: List[str] = []
    word = ""
    for ch in text:
        if _is_word_char(ch):
            word += ch
            continue
        if word:
            raw.append(word)
            word = ""
        raw.append(" " if ch.isspace() else ch)
    if word:
        raw.append(word)

    tokens: List[str] = []
    glue_next = False
    for piece in raw:
        if piece == " ":
            if tokens and tokens[-1] == " ":
                continue
            tokens.append(piece)
            glue_next = False
        elif glue_next and tokens:
            tokens[-1] += piece
            glue_next = piece[-1] in NO_LINE_END
        elif piece[0] in NO_LINE_START and tokens and tokens[-1] != " ":
            tokens[-1] += piece
        else:
            tokens.append(piece)
            glue_next = piece[-1] in NO_LINE_END
    return tokens


def _split_oversized(token: str, measure: Callable[[str], float], max_width: float) -> List[str]:
    """單一單位就比整行寬（例如超長網址）時，只好逐字切開。"""
    parts: List[str] = []
    current = ""
    for ch in token:
        if current and measure(current + ch) > max_width:
            parts.append(current)
            current = ch
        else:
            current += ch
    if current:
        parts.append(current)
    return parts


def wrap_text(text: str, measure: Callable[[str], float], max_width: float) -> List[str]:
    """依實際量到的像素寬度斷行。

    measure(字串) 回傳像素寬度。中日韓文字逐字可斷、ASCII 單字保持完整，
    收尾標點（，。、？等）不會落在行首。
    """
    text = " ".join(str(text or "").split())
    if not text:
        return []
    lines: List[str] = []
    current = ""
    for token in _tokenize(text):
        if token == " ":
            if current:
                current += " "
            continue
        if measure((current + token).rstrip()) <= max_width:
            current += token
            continue
        if current.strip():
            lines.append(current.rstrip())
        current = ""
        if measure(token) <= max_width:
            current = token
            continue
        pieces = _split_oversized(token, measure, max_width)
        lines.extend(pieces[:-1])
        current = pieces[-1] if pieces else ""
    if current.strip():
        lines.append(current.rstrip())
    return lines


def truncate_lines(
    lines: Sequence[str], measure: Callable[[str], float], max_width: float, max_lines: int
) -> List[str]:
    """超過 max_lines 時截斷，最後一行補上刪節號並保證不超過寬度。"""
    lines = list(lines)
    if len(lines) <= max_lines:
        return lines
    kept = lines[:max_lines]
    last = kept[-1].rstrip()
    strip_chars = "".join(NO_LINE_START | NO_LINE_END) + " "
    last = last.rstrip(strip_chars)
    while last and measure(last + ELLIPSIS) > max_width:
        last = last[:-1].rstrip(strip_chars)
    kept[-1] = last + ELLIPSIS
    return kept


def _balance(text: str, measure: Callable[[str], float], max_width: float, lines: List[str]) -> List[str]:
    """在行數不變的前提下挑比較好看的斷法：各行寬度接近，並盡量斷在標點之後。

    用動態規劃在所有合法斷點中找成本最低的組合；找不到就沿用原本的貪婪結果。
    """
    count = len(lines)
    if count < 2:
        return lines
    tokens = _tokenize(" ".join(str(text or "").split()))
    total = len(tokens)
    if total > 400:
        return lines
    infinity = float("inf")

    def line_cost(start: int, end: int, is_last: bool) -> float:
        if tokens[start] == " ":
            return infinity
        line = "".join(tokens[start:end]).rstrip()
        width = measure(line)
        if not line or width > max_width:
            return infinity
        cost = (width / max_width) ** 2
        if not is_last and line[-1] in NO_LINE_START:
            cost -= 0.1
        return cost

    # best[k][j]：前 j 個單位排成 k 行的最低成本
    best = [[infinity] * (total + 1) for _ in range(count + 1)]
    back = [[0] * (total + 1) for _ in range(count + 1)]
    best[0][0] = 0.0
    for k in range(1, count + 1):
        for end in range(k, total + 1):
            is_last = end == total
            if is_last != (k == count):
                continue
            for start in range(end - 1, k - 2, -1):
                if best[k - 1][start] == infinity:
                    continue
                cost = line_cost(start, end, is_last)
                if cost == infinity:
                    if measure("".join(tokens[start:end]).strip()) > max_width:
                        break
                    continue
                if best[k - 1][start] + cost < best[k][end]:
                    best[k][end] = best[k - 1][start] + cost
                    back[k][end] = start
    if best[count][total] == infinity:
        return lines
    result: List[str] = []
    end = total
    for k in range(count, 0, -1):
        start = back[k][end]
        result.append("".join(tokens[start:end]).strip())
        end = start
    result.reverse()
    return result


def fit_title(
    title: str,
    measure_for_size: Callable[[int], Callable[[str], float]],
    max_width: float,
    max_lines: int = MAX_TITLE_LINES,
    sizes: Sequence[int] = TITLE_SIZES,
    max_height: Optional[float] = None,
) -> Tuple[int, List[str]]:
    """由大到小挑出能在 max_lines 行內排完的字級；最小字級仍排不下就截斷加刪節號。

    給了 max_height 時，整段文字的高度（行數 x 字級 x LINE_SPACING）也不能超過它。
    """
    size = sizes[-1]
    lines: List[str] = []
    for size in sizes:
        measure = measure_for_size(size)
        lines = wrap_text(title, measure, max_width)
        too_tall = max_height is not None and len(lines) * size * LINE_SPACING > max_height
        if len(lines) <= max_lines and not too_tall:
            return size, _balance(title, measure, max_width, lines)
    return size, truncate_lines(lines, measure_for_size(size), max_width, max_lines)


# ---------- 繪圖 ----------

def _hex_to_rgb(value: str) -> Tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _mix(a: Tuple[int, int, int], b: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))  # type: ignore[return-value]


def _load_font(path: str, size: int):
    """載入字型；.ttc 字型集裡優先挑繁體中文（TC / HK）字面。"""
    from PIL import ImageFont

    if not path.lower().endswith(".ttc"):
        return ImageFont.truetype(path, size)
    first = None
    for index in range(12):
        try:
            font = ImageFont.truetype(path, size, index=index)
        except (OSError, ValueError):
            break
        if first is None:
            first = font
        family = " ".join(str(part or "") for part in font.getname())
        if " TC" in family or "CJK TC" in family or "JhengHei" in family:
            return font
    if first is None:
        raise OSError("無法載入字型：" + path)
    return first


def _gradient(dark: Tuple[int, int, int], mid: Tuple[int, int, int]):
    """左上到右下的對角漸層。先畫小圖再放大，速度快且結果固定。"""
    from PIL import Image

    small_w, small_h = 120, 63
    data = []
    for y in range(small_h):
        for x in range(small_w):
            t = (x / (small_w - 1) + y / (small_h - 1)) / 2
            data.append(int(round(t * 255)))
    mask = Image.new("L", (small_w, small_h))
    mask.putdata(data)
    mask = mask.resize((CARD_WIDTH, CARD_HEIGHT), Image.BICUBIC)
    base = Image.new("RGB", (CARD_WIDTH, CARD_HEIGHT), dark)
    top = Image.new("RGB", (CARD_WIDTH, CARD_HEIGHT), mid)
    return Image.composite(top, base, mask)


def _render(
    title: str,
    category_name: str,
    palette: Tuple[str, str, str, str],
    site_title: str,
    out_path: str,
    date_text: str,
    font_file: str,
) -> None:
    from PIL import Image, ImageDraw, ImageFilter

    dark, mid, light, accent = (_hex_to_rgb(c) for c in palette)
    white = (255, 255, 255)
    rng = random.Random(int(hashlib.sha256(title.encode("utf-8")).hexdigest()[:12], 16))

    image = _gradient(dark, mid).convert("RGBA")

    # 柔和的半透明圓，偏向右側，讓左邊的文字區保持乾淨。
    blobs = Image.new("RGBA", image.size, (0, 0, 0, 0))
    blob_draw = ImageDraw.Draw(blobs)
    for _ in range(5):
        cx = rng.randint(CARD_WIDTH // 3, CARD_WIDTH + 60)
        cy = rng.randint(-40, CARD_HEIGHT + 40)
        radius = rng.randint(130, 290)
        colour = rng.choice([mid, light, light])
        alpha = rng.randint(26, 58)
        blob_draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=colour + (alpha,))
    blobs = blobs.filter(ImageFilter.GaussianBlur(48))
    image = Image.alpha_composite(image, blobs)

    # 一個清楚的點綴色圓環，呼應網站封面的抽象風格。
    rings = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ring_draw = ImageDraw.Draw(rings)
    rx = rng.randint(CARD_WIDTH - 230, CARD_WIDTH - 110)
    ry = rng.randint(70, 150)
    rr = rng.randint(120, 170)
    ring_draw.ellipse((rx - rr, ry - rr, rx + rr, ry + rr), outline=light + (70,), width=3)
    ring_draw.ellipse((rx - rr - 46, ry - rr - 46, rx + rr + 46, ry + rr + 46), outline=light + (36,), width=2)
    image = Image.alpha_composite(image, rings).convert("RGB")
    draw = ImageDraw.Draw(image)

    name = os.path.basename(font_file).lower()
    is_bold = any(hint in name for hint in _BOLD_HINTS)
    stroke = 0 if is_bold else 1  # 沒有粗體字重時用描邊模擬

    max_width = CARD_WIDTH - MARGIN * 2
    fonts = {}

    def measure_for_size(size: int) -> Callable[[str], float]:
        if size not in fonts:
            fonts[size] = _load_font(font_file, size)
        font = fonts[size]
        return lambda text: font.getlength(text) + stroke * 2

    # 分類標籤
    chip_bottom = MARGIN
    category_name = " ".join(str(category_name or "").split())
    if category_name:
        chip_font = _load_font(font_file, 26)
        pad_x, chip_h = 22, 50
        chip_w = int(chip_font.getlength(category_name)) + pad_x * 2
        chip_w = min(chip_w, max_width)
        draw.rounded_rectangle((MARGIN, MARGIN, MARGIN + chip_w, MARGIN + chip_h), radius=chip_h // 2, fill=accent)
        draw.text(
            (MARGIN + pad_x, MARGIN + chip_h // 2),
            category_name,
            font=chip_font,
            fill=_mix(dark, (0, 0, 0), 0.35),
            anchor="lm",
            stroke_width=stroke,
            stroke_fill=_mix(dark, (0, 0, 0), 0.35),
        )
        chip_bottom = MARGIN + chip_h

    # 頁尾：點綴圓點 + 站名 + 日期
    footer_font = _load_font(font_file, 28)
    footer_y = CARD_HEIGHT - MARGIN - 14
    dot_r = 8
    draw.ellipse((MARGIN, footer_y - dot_r, MARGIN + dot_r * 2, footer_y + dot_r), fill=accent)
    footer_x = MARGIN + dot_r * 2 + 16
    site_title = " ".join(str(site_title or "").split())
    date_text = " ".join(str(date_text or "").split())
    footer_colour = _mix(light, white, 0.55)
    if site_title:
        draw.text(
            (footer_x, footer_y), site_title, font=footer_font, fill=white, anchor="lm",
            stroke_width=stroke, stroke_fill=white,
        )
        footer_x += int(footer_font.getlength(site_title)) + 18
    if date_text:
        if site_title:
            draw.ellipse((footer_x - 3, footer_y - 3, footer_x + 3, footer_y + 3), fill=footer_colour)
            footer_x += 3 + 18
        draw.text((footer_x, footer_y), date_text, font=footer_font, fill=footer_colour, anchor="lm")
    footer_top = footer_y - 24

    # 標題：在標籤與頁尾之間垂直置中
    area_top = chip_bottom + 28
    area_bottom = footer_top - 28
    size, lines = fit_title(title, measure_for_size, max_width, max_height=area_bottom - area_top)
    title_font = fonts[size]
    line_height = int(round(size * LINE_SPACING))
    block_h = line_height * len(lines)
    y = area_top + max(0, (area_bottom - area_top - block_h) // 2)
    for line in lines:
        draw.text(
            (MARGIN, y + line_height // 2), line, font=title_font, fill=white, anchor="lm",
            stroke_width=stroke, stroke_fill=white,
        )
        y += line_height

    parent = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(parent, exist_ok=True)
    image.save(out_path, format="PNG", optimize=True)


def render_share_card(
    title: str,
    category_name: str,
    palette: Tuple[str, str, str, str],
    site_title: str,
    out_path: str,
    date_text: str = "",
    font_path: Optional[str] = None,
) -> bool:
    """畫一張 1200x630 的 PNG 分享卡。

    palette 為 (深底, 中間色, 亮色, 點綴色) 的十六進位色碼，與 site_builder.PALETTES 相同。
    成功寫檔回傳 True；缺 Pillow、沒有中日韓字型或任何錯誤都回傳 False，不會丟出例外。
    同一組輸入（含同一個字型）產生的檔案位元組完全相同。
    """
    try:
        try:
            import PIL  # noqa: F401
        except ImportError:
            logger.warning("未安裝 Pillow，略過分享卡：%s", out_path)
            return False

        font_file = font_path if font_path and os.path.isfile(font_path) else None
        if font_file is None:
            if font_path:
                logger.warning("指定的字型不存在（%s），改用系統字型", font_path)
            font_file = find_cjk_font()
        if not font_file:
            logger.warning("找不到中日韓字型，略過分享卡：%s（可設定 SITE_FONT_PATH 或安裝 fonts-noto-cjk）", out_path)
            return False

        _render(str(title or ""), category_name, palette, site_title, out_path, date_text, font_file)
        return True
    except Exception as exc:  # 分享卡是加分項，任何錯誤都不該中斷建站
        logger.warning("分享卡產生失敗（%s）：%s", out_path, exc)
        return False

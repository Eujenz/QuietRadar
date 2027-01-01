"""文字與網址的確定性處理：台灣繁中在地化、標題清洗、URL 正規化。不連網、不呼叫 LLM。"""
import html
import re
from datetime import datetime, timedelta, timezone
from typing import Any, List
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

try:
    from zoneinfo import ZoneInfo
    TAIPEI_TZ = ZoneInfo("Asia/Taipei")
except Exception:
    TAIPEI_TZ = timezone(timedelta(hours=8))


def get_taipei_now() -> datetime:
    """取得台灣時區 (Asia/Taipei, UTC+8) 當前時間"""
    return datetime.now(TAIPEI_TZ)

try:
    import opencc
    _OPENCC_CONVERTER = opencc.OpenCC('s2twp.json')
    def to_taiwan_traditional(text: str) -> str:
        if not text:
            return ""
        return _OPENCC_CONVERTER.convert(text)
except Exception:
    def to_taiwan_traditional(text: str) -> str:
        return text or ""


COMMON_TRACKING_PARAMS = {
    # UTM 行銷追蹤參數
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    # 常見推薦與管道參數
    "ref", "referrer", "source", "channel", "spm", "from",
    # 時間戳記與隨機快取擊穿參數
    "_t", "timestamp", "_", "random", "t",
    # 社群分享參數
    "share_token", "share_id", "share_from",
}

def normalize_url(url: str) -> str:
    """
    標準化 URL，去除行銷追蹤參數、時間戳記與 #fragment，並按字母序重排參數。
    確保 SQLite 防重指紋 100% 穩定，避免因 URL 動態帶參導致重複研讀。
    """
    if not url:
        return url
    try:
        parsed = urlparse(url.strip())
        if not parsed.query:
            # 移除 fragment
            return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, "", ""))

        params = parse_qs(parsed.query, keep_blank_values=True)
        filtered = {
            k: v for k, v in params.items()
            if k.lower() not in COMMON_TRACKING_PARAMS and not k.lower().startswith("utm_")
        }

        if not filtered:
            return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, "", ""))

        sorted_params = []
        for k in sorted(filtered.keys()):
            for v in filtered[k]:
                sorted_params.append((k, v))

        new_query = urlencode(sorted_params)
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, ""))
    except Exception:
        return url.strip()

def extract_keywords_from_list(items: List[str]) -> List[str]:
    kws = set()
    for item in items:
        parts = re.split(r'[（）()、，,／/\s+、。\-—:：]+', item)
        for p in parts:
            p = p.strip()
            if len(p) >= 2:
                kws.add(p.lower())
    return list(kws)

# RSS 標題清洗：完整標籤、未閉合的標籤殘渣（如「<div data-v-xxx= class=abstract」）、開頭裝飾符號
_FEED_TITLE_TAG_RE = re.compile(r'</?[A-Za-z][^<>]*>')
_FEED_TITLE_DANGLING_TAG_RE = re.compile(r'<(?:[A-Za-z][\w:-]*(?=[\s/>]|$)|/|!)')
_FEED_TITLE_LEADING_DECOR_RE = re.compile(
    '^[\\s\u2022\u00b7\u25a0-\u25ff\u2600-\u27bf\u2b00-\u2bff\ufe0f\u200d\U0001F000-\U0001FAFF]+'
)
_FEED_TITLE_MIN_DUP_HALF = 6

def clean_feed_title(raw_title: str) -> str:
    """確定性清洗 RSS 標題（僅供顯示；去重指紋仍以清洗前標題計算，避免舊文章被重複處理）。

    html-unescape → 去除 HTML 標籤並自未閉合標籤殘渣處截斷 → 收斂空白 →
    去除開頭裝飾 emoji/符號 → 去除整題重複（"XX"/"X X" → "X"）。永不回傳空字串。
    """
    original = re.sub(r'\s+', ' ', str(raw_title or '')).strip()
    title = html.unescape(original)
    title = _FEED_TITLE_TAG_RE.sub(' ', title)
    dangling = _FEED_TITLE_DANGLING_TAG_RE.search(title)
    if dangling:
        title = title[:dangling.start()]
    title = re.sub(r'\s+', ' ', title).strip()
    title = _FEED_TITLE_LEADING_DECOR_RE.sub('', title).strip()

    half = len(title) // 2
    if half >= _FEED_TITLE_MIN_DUP_HALF:
        if len(title) % 2 == 0 and title[:half] == title[half:]:
            title = title[:half].strip()
        elif len(title) % 2 == 1 and title[half] == ' ' and title[:half] == title[half + 1:]:
            title = title[:half].strip()

    return title or original

def scrub_urls(text: str) -> str:
    """
    全域 URL 脫敏過濾器 (Input URL Scrubber)。
    使用粗暴積極阻斷模式將任何疑似 URL 替換為 [URL_REMOVED]，確保 No URL Seen 邊界。
    """
    if not text:
        return text or ""
    return re.sub(r'(?i)(?:https?://|www\.)\S+', '[URL_REMOVED]', text)


BUZZWORD_REPLACEMENTS = [
    # 典型大陸黑話與空泛虛詞（轉換為大白話）
    (r"執行閉環", "完整交付工作流"),
    (r"商業閉環", "商業運作機制"),
    (r"形成閉環", "跑通完整流程"),
    (r"閉環", "工作流"),
    (r"全面賦能", "實質提升"),
    (r"賦能", "協助"),
    (r"抓手", "切入點"),
    (r"打法", "做法"),
    (r"顆粒度", "精細度"),
    (r"心智", "認知"),
    (r"下沉市場", "基層市場"),
    (r"下沉", "深入基層"),
    (r"沉澱", "累積"),
    (r"搓出一個", "做出一套"),
    (r"搓出", "做出一套"),
    (r"業務飛輪", "正向循環"),
    (r"飛輪", "正向循環"),
    (r"載體", "工具"),
    (r"組合拳", "多元策略"),
    (r"背書", "保證"),
    (r"調優", "調校"),
    (r"對標", "參考"),
    (r"拉齊", "同步"),
    (r"複盤", "檢討"),
    (r"佈局", "規劃"),
    (r"賽道", "領域"),
    (r"一人操盤手", "獨立開發者"),
    (r"單人操盤手", "獨立開發者"),
    (r"操盤手", "獨立開發者"),

    # 大陸日常與科技用語 ➔ 台灣在地用語
    (r"互聯網", "網路"),
    (r"群聊", "群組"),
    (r"批註", "註記"),
    (r"運營", "營運"),
    (r"行業", "產業"),
    (r"搭建", "建構"),
    (r"緩存", "快取"),
    (r"算法", "演算法"),
    (r"服務器", "伺服器"),
    (r"項目", "專案"),
    (r"用戶", "使用者"),
    (r"信息", "資訊"),
    (r"視頻", "影片"),
    (r"音頻", "音訊"),
    (r"網關", "閘道"),
    (r"鏈接", "連結"),
    (r"默認", "預設"),
    (r"屏幕", "螢幕"),
    (r"內存", "記憶體"),
    (r"接口", "介面"),
    (r"標品", "標準品"),
    (r"軟件", "軟體"),
    (r"硬件", "硬體"),
    (r"支持", "支援"),
    (r"渠道", "管道"),
    (r"質量", "品質"),
    (r"水平", "水準"),

    # OpenCC s2twp 的過度轉換修正（了→瞭、扩展→擴充套件、参数→引數、刷新→重新整理）
    (r"(說明|表明|證明|闡明|指明|點明|講明|寫明|標明)瞭", r"\1了"),
    (r"擴充套件", "擴展"),
    (r"為瞭解(?=決|除|開|套|鎖|脫|圍|釋|放)", "為了解"),
    (r"引數", "參數"),
    (r"重新整理(?=[^，。、\s]{0,4}(紀錄|記錄|新高|新低))", "刷新"),
]

# 典型情緒化亢奮 Emoji (須予清除，但保留排版與結構符號如 ▪、｜、——、🎯、⚡、✨、💡、📰)
HYPE_EMOJIS_PATTERN = re.compile(r'[🚀🔥🎉😱💪👏💥🤩🥳💯]')


def sanitize_taiwan_terms(text: str) -> str:
    """
    確定性過濾：
    1. 清除大陸黑話與轉換為台灣在地用語，全域轉換為台灣繁體慣用語 (OpenCC s2twp)。
    2. 濾除典型情緒化亢奮 Emoji (🚀, 🔥, 🎉, 😱, 💪, 👏, 💥, 🤩, 🥳, 💯)，保留排版與結構符號。
    3. 自動降級驚嘆號：將全形「！」與非 Markdown 語法（非 ![ 且非 !=）之半形「!」平緩替換為全形句號「。」。
    """
    if not text:
        return text
    # 1. 先用 OpenCC 轉換簡體字並做標準台灣詞彙轉換 (s2twp: Simplified to Traditional Taiwan with Phrases)
    text = to_taiwan_traditional(text)
    # 2. 再套用自訂大廠黑話與特定科技用語洗滌字典
    for pattern, repl in BUZZWORD_REPLACEMENTS:
        text = re.sub(pattern, repl, text)
    # 3. 濾除典型情緒化亢奮 Emoji
    text = HYPE_EMOJIS_PATTERN.sub('', text)
    # 4. 驚嘆號自動降級：全形「！」與非 Markdown 圖片或比較運算子（非 ![ 與 !=）的半形「!」轉換為全形句號「。」
    text = re.sub(r'！+', '。', text)
    text = re.sub(r'!+(?![\[=])', '。', text)
    text = re.sub(r'。{2,}', '。', text)
    return text


def iter_strings(value: Any):
    """遞迴產生字典、列表或純文字中所有的字串值"""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from iter_strings(v)
    elif isinstance(value, (list, tuple, set)):
        for v in value:
            yield from iter_strings(v)


# OpenCC s2twp 偏好的字形，台灣媒體實際上較少使用
_TW_VARIANTS = [("許可權", "權限"), ("平臺", "平台"), ("臺灣", "台灣"), ("臺北", "台北"), ("指令碼", "腳本"), ("說明瞭", "說明了")]


def polish(text: str) -> str:
    """給成品用的最後潤飾：在地化洗滌加上台灣常用字形。不可用於計算指紋的標題（會改變既有去重結果）。"""
    text = sanitize_taiwan_terms(text)
    for a, b in _TW_VARIANTS:
        text = text.replace(a, b)
    return text

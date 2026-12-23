"""環境體檢：設定檔、Prompt、資料庫、TrendRadar、LLM 與 Bark。"""
import os
from typing import Callable

import httpx
import yaml

from quietradar.editor import DEFAULT_LLM_MODEL


def run_doctor(count_processed: Callable[[], int]) -> bool:
    print("\n🩺 正在進行 QuietRadar 系統環境健康體檢...\n" + "=" * 60)
    all_pass = True

    def check(name: str, func: Callable[[], str], critical: bool = True) -> None:
        nonlocal all_pass
        try:
            print(f"✅ {name}: {func()}")
        except Exception as e:
            all_pass = all_pass and not critical
            print(f"{'❌' if critical else '⚠️'} {name}: {e}")

    config = {}

    def _config() -> str:
        with open("sources.yaml", "r", encoding="utf-8") as f:
            config.update(yaml.safe_load(f))
        platforms = [p for p in config.get("hotlist", {}).get("platforms", []) if p.get("enabled", True)]
        return f"{len(config.get('sources', []))} 個訂閱來源、{len(platforms)} 個熱榜平台"

    def _prompt() -> str:
        name = config.get("pipeline_settings", {}).get("active_prompt_template", "editorial")
        if not os.path.exists(os.path.join("prompts", f"{name}.md")):
            raise RuntimeError(f"找不到 prompts/{name}.md，將使用內建模板")
        return f"使用中的模板 [{name}]"

    def _topics() -> str:
        from quietradar.trends import TOPICS_FILE, TopicBook
        groups = TopicBook().groups
        if not groups:
            raise RuntimeError(f"{TOPICS_FILE} 沒有可用主題，趨勢雷達會是空的")
        return f"{len(groups)} 個追蹤主題"

    def _store() -> str:
        import trendradar
        from quietradar.collector import RadarStore
        from quietradar.text import get_taipei_now
        store = RadarStore()
        try:
            n = len(store.load_hotlist(get_taipei_now(), hours=24))
        finally:
            store.close()
        return f"TrendRadar {trendradar.__version__}，近 24 小時已收集熱榜 {n} 則"

    def _llm() -> str:
        key = os.getenv("LLM_API_KEY", "")
        url = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
        model = os.getenv("LLM_MODEL", "").strip() or DEFAULT_LLM_MODEL
        if not key or key.startswith("your_"):
            raise RuntimeError("尚未在 .env 中設定有效的 LLM_API_KEY")
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(f"{url}/chat/completions", headers={"Authorization": f"Bearer {key}"},
                               json={"model": model, "messages": [{"role": "user", "content": "ping"}], "max_tokens": 2})
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:100]}")
        return f"{url} 模型 [{model}] 回應正常"

    def _bark() -> str:
        key = os.getenv("BARK_DEVICE_KEY", "")
        url = os.getenv("BARK_SERVER_URL", "https://api.day.app").rstrip("/")
        if not key or key.startswith("your_"):
            raise RuntimeError("尚未在 .env 中設定 BARK_DEVICE_KEY（推播將略過）")
        with httpx.Client(timeout=8.0) as client:
            return f"{url} 回應 HTTP {client.get(f'{url}/ping').status_code}"

    check("設定檔", _config)
    check("Prompt 模板", _prompt, critical=False)
    check("追蹤主題", _topics, critical=False)
    check("防重資料庫", lambda: f"已處理 {count_processed()} 篇文章")
    check("收集資料庫", _store)
    check("LLM 服務", _llm)
    check("Bark 推播", _bark, critical=False)
    print("=" * 60)
    print("🎉 體檢完成：核心狀態良好\n" if all_pass else "⚠️ 體檢完成：有關鍵設定需要修正，請參考上方提示\n")
    return all_pass

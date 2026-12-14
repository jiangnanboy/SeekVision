"""OpenAI 兼容的 LLM 客户端（Function Calling）。

支持任意 OpenAI 兼容接口（OpenAI / DeepSeek / 本地 vLLM / Ollama 等），
通过环境变量配置：

    * LLM_API_KEY   —— API Key（也兼容 OPENAI_API_KEY）
    * LLM_BASE_URL  —— 接口地址，默认 https://api.openai.com/v1（也兼容 OPENAI_BASE_URL）
    * LLM_MODEL     —— 模型名，默认 gpt-4o-mini（也兼容 OPENAI_MODEL）
"""

import json
import os

import httpx


def get_config() -> dict:
    return {
        "api_key": os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or "",
        "base_url": (os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
        "model": os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini",
    }


def _effective_config(override: dict = None) -> dict:
    """环境变量为默认，override（来自请求）优先，用于前端界面配置。"""
    cfg = get_config()
    override = override or {}
    if override.get("api_key"):
        cfg["api_key"] = override["api_key"]
    if override.get("base_url"):
        cfg["base_url"] = override["base_url"].rstrip("/")
    if override.get("model"):
        cfg["model"] = override["model"]
    return cfg


def is_configured(override: dict = None) -> bool:
    return bool(_effective_config(override)["api_key"])


def chat(messages: list, tools: list = None, max_tokens: int = 1024, temperature: float = 0.2, override: dict = None) -> dict:
    """调用 chat/completions，返回完整 JSON 响应。"""
    cfg = _effective_config(override)
    if not cfg["api_key"]:
        raise RuntimeError("未配置 LLM API Key（请在智能助手面板点「配置」填写，或设置 LLM_API_KEY 环境变量）")

    payload = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    url = f"{cfg['base_url']}/chat/completions"
    headers = {"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"}
    with httpx.Client(timeout=120) as client:
        resp = client.post(url, headers=headers, json=payload)
    resp.raise_for_status()
    data = resp.json()
    if "choices" not in data:
        raise RuntimeError(f"LLM 响应异常：{json.dumps(data, ensure_ascii=False)[:300]}")
    return data

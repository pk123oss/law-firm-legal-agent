import json
import re
from typing import AsyncGenerator, List, Dict, Any, Optional
import httpx
from app.config import settings

CONTEXT_WINDOW = 4096


def collect_metrics(data: dict, metrics: Optional[dict]) -> None:
    """Only copy numeric counters from Ollama. Durations are in nanoseconds."""
    if metrics is None:
        return
    for key in ("prompt_eval_count", "eval_count", "load_duration", "prompt_eval_duration",
                "eval_duration", "total_duration"):
        value = data.get(key)
        if type(value) is int and value >= 0:
            metrics[key] = value


async def ollama_chat(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.2,
    json_mode: bool = False,
    timeout: Optional[float] = None,
    metrics: Optional[dict] = None,
) -> str:
    """Call local Ollama /api/chat endpoint with no artificial timeout."""
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    payload: Dict[str, Any] = {
        "model": model or settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": temperature, "num_ctx": CONTEXT_WINDOW},
    }
    if json_mode:
        payload["format"] = "json"

    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout)) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        collect_metrics(data, metrics)
        return data.get("message", {}).get("content", "").strip()


async def ollama_chat_stream(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.2,
    metrics: Optional[dict] = None,
) -> AsyncGenerator[str, None]:
    """Stream tokens from local Ollama /api/chat with no timeout limit."""
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    payload: Dict[str, Any] = {
        "model": model or settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": True,
        "keep_alive": "30m",
        "options": {"temperature": temperature, "num_ctx": CONTEXT_WINDOW},
    }

    async with httpx.AsyncClient(timeout=httpx.Timeout(None)) as client:
        async with client.stream("POST", url, json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if chunk.get("error"):
                    raise RuntimeError("Ollama 生成异常")
                delta = chunk.get("message", {}).get("content", "")
                if delta:
                    yield delta
                if chunk.get("done"):
                    collect_metrics(chunk, metrics)
                    return
            raise RuntimeError("Ollama 响应提前中断")


def extract_json_safe(text: str) -> Dict[str, Any]:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        text = m.group(1).strip()
    else:
        brace = re.search(r"\{[\s\S]*\}", text)
        if brace:
            text = brace.group(0)
    return json.loads(text)

import httpx


async def ollama_chat(model: str, messages: list[dict], temperature: float = 0.2) -> str:
    url = "http://localhost:11434/api/chat"
    payload = {
        "model": model,
        "messages": messages,
        "options": {"temperature": temperature},
        "stream": False
    }
    async with httpx.AsyncClient(timeout=120.0) as c:
        r = await c.post(url, json=payload)
        r.raise_for_status()
        data = r.json()
        return (data.get("message") or {}).get("content") or ""

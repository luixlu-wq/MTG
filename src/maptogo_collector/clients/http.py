import asyncio
import time
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from ..config import settings


class RateLimiter:
    def __init__(self, rps: float):
        self.min_interval = 1.0 / max(rps, 0.1)
        self._last = 0.0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            now = time.time()
            sleep = self.min_interval - (now - self._last)
            if sleep > 0:
                await asyncio.sleep(sleep)
            self._last = time.time()


limiter = RateLimiter(settings.REQUESTS_PER_SEC)


def _client(extra_headers: dict | None = None):
    headers = {
        "User-Agent": settings.USER_AGENT,
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        "Accept-Encoding": "gzip, deflate, br",
    }
    if extra_headers:
        headers.update(extra_headers)

    return httpx.AsyncClient(
        timeout=httpx.Timeout(60.0),
        headers=headers,
        follow_redirects=True,
        http2=True,
    )


@retry(wait=wait_exponential(min=1, max=20), stop=stop_after_attempt(5))
async def get_text(url: str) -> str:
    await limiter.wait()
    async with _client() as c:
        r = await c.get(url)
        r.raise_for_status()
        return r.text


@retry(wait=wait_exponential(min=1, max=20), stop=stop_after_attempt(5))
async def get_json(url: str, params: dict | None = None) -> dict:
    await limiter.wait()
    async with _client({"Accept": "application/json"}) as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.json()


@retry(wait=wait_exponential(min=1, max=20), stop=stop_after_attempt(5))
async def post_form(url: str, data: dict) -> dict:
    await limiter.wait()
    async with _client({"Accept": "application/json"}) as c:
        r = await c.post(url, data=data)
        r.raise_for_status()
        return r.json()


@retry(wait=wait_exponential(min=1, max=20), stop=stop_after_attempt(4))
async def get_bytes(url: str, referer: str | None = None) -> bytes:
    """
    For media downloads. We add Referer for Wikimedia to reduce 403 risk.
    If still 403, caller should catch and skip (don’t crash the crawl).
    """
    await limiter.wait()
    headers = {}
    if referer:
        headers["Referer"] = referer
        headers["Accept"] = "image/avif,image/webp,image/*,*/*;q=0.8"

    async with _client(headers) as c:
        r = await c.get(url)
        r.raise_for_status()
        return r.content

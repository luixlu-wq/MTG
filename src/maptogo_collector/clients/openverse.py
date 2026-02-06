from __future__ import annotations

from ..config import settings
from .http import get_json


def _license_filter() -> str:
    allow = (settings.OPENVERSE_LICENSES or "").strip()
    if not allow:
        return ""
    parts = [p.strip() for p in allow.split(",") if p.strip()]
    return ",".join(parts)


async def search_images(query: str, per_page: int = 10, page: int = 1) -> list[dict]:
    """
    Search Openverse images API. Returns raw result dicts.
    """
    url = f"{settings.OPENVERSE_URL.rstrip('/')}/v1/images/"
    params = {
        "q": query,
        "page_size": per_page,
        "page": page,
    }
    license_filter = _license_filter()
    if license_filter:
        params["license"] = license_filter
    data = await get_json(url, params=params)
    return data.get("results") or []

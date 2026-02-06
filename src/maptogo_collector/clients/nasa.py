from __future__ import annotations

import logging
from typing import Any

from .http import get_json
from ..config import settings

_log = logging.getLogger(__name__)

NASA_SEARCH = "https://images-api.nasa.gov/search"


def _build_attribution(item: dict) -> str:
    title = (item.get("title") or "").strip()
    photographer = (item.get("photographer") or "").strip()
    center = (item.get("center") or "").strip()
    nasa_id = (item.get("nasa_id") or "").strip()
    url = (item.get("url") or "").strip()
    parts = [p for p in [title, photographer, center, nasa_id, url] if p]
    return " | ".join(parts)


async def search_images(query: str, per_page: int = 6) -> list[dict]:
    params: dict[str, Any] = {
        "q": query,
        "media_type": "image",
        "page": "1",
    }
    # Optional API key (NASA supports DEMO_KEY for some endpoints, but not required here)
    if settings.NASA_API_KEY:
        params["api_key"] = settings.NASA_API_KEY

    data = await get_json(NASA_SEARCH, params=params)
    collection = data.get("collection") or {}
    items = collection.get("items") or []
    out = []
    for it in items:
        links = it.get("links") or []
        href = ""
        for l in links:
            if l.get("rel") == "preview" or l.get("render") == "image":
                href = l.get("href") or ""
                if href:
                    break
        if not href and links:
            href = links[0].get("href") or ""
        if not href:
            continue
        data0 = (it.get("data") or [{}])[0]
        payload = {
            "title": data0.get("title") or "",
            "description": data0.get("description") or "",
            "photographer": data0.get("photographer") or "",
            "center": data0.get("center") or "",
            "nasa_id": data0.get("nasa_id") or "",
            "url": href,
        }
        out.append({
            "source": "nasa",
            "title": payload["title"] or payload["nasa_id"],
            "url": href,
            "license": "public_domain",
            "mime": "",
            "attribution": _build_attribution(payload),
            "extra": payload,
        })
        if len(out) >= per_page:
            break
    return out

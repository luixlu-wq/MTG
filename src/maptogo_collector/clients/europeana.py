from __future__ import annotations

import logging
from typing import Any

from .http import get_json
from ..config import settings

_log = logging.getLogger(__name__)


def _search_url() -> str:
    return settings.EUROPEANA_SEARCH_URL or "https://api.europeana.eu/record/v2/search.json"


def _build_attribution(item: dict) -> str:
    title = (item.get("title") or "").strip()
    provider = (item.get("dataProvider") or "").strip()
    rights = (item.get("rights") or "").strip()
    url = (item.get("landingPage") or item.get("guid") or "").strip()
    parts = [p for p in [title, provider, rights, url] if p]
    return " | ".join(parts)


async def search_images(query: str, per_page: int = 6, reusability: str | None = None) -> list[dict]:
    if not settings.EUROPEANA_API_KEY:
        return []

    params: dict[str, Any] = {
        "wskey": settings.EUROPEANA_API_KEY,
        "query": query,
        "media": "true",
        "profile": "standard",
        "rows": str(per_page),
        "qf": "TYPE:IMAGE",
    }
    if reusability:
        params["reusability"] = reusability

    data = await get_json(_search_url(), params=params)
    items = data.get("items") or []
    out = []
    for it in items:
        # Prefer edmPreview for a direct image thumbnail
        preview = (it.get("edmPreview") or [])
        url = preview[0] if isinstance(preview, list) and preview else ""
        if not url:
            url = (it.get("edmIsShownBy") or "") or (it.get("edmIsShownAt") or "")
        if not url:
            continue
        out.append({
            "source": "europeana",
            "title": (it.get("title") or [""])[0] if isinstance(it.get("title"), list) else it.get("title"),
            "url": url,
            "license": (it.get("rights") or [""])[0] if isinstance(it.get("rights"), list) else it.get("rights"),
            "mime": "",
            "attribution": _build_attribution({
                "title": (it.get("title") or [""])[0] if isinstance(it.get("title"), list) else it.get("title"),
                "dataProvider": (it.get("dataProvider") or [""])[0] if isinstance(it.get("dataProvider"), list) else it.get("dataProvider"),
                "rights": (it.get("rights") or [""])[0] if isinstance(it.get("rights"), list) else it.get("rights"),
                "landingPage": (it.get("edmIsShownAt") or [""])[0] if isinstance(it.get("edmIsShownAt"), list) else it.get("edmIsShownAt"),
                "guid": it.get("guid") or "",
            }),
            "extra": {
                "guid": it.get("guid") or "",
                "landing_page": (it.get("edmIsShownAt") or [""])[0] if isinstance(it.get("edmIsShownAt"), list) else it.get("edmIsShownAt"),
                "provider": (it.get("provider") or [""])[0] if isinstance(it.get("provider"), list) else it.get("provider"),
                "data_provider": (it.get("dataProvider") or [""])[0] if isinstance(it.get("dataProvider"), list) else it.get("dataProvider"),
                "rights": (it.get("rights") or [""])[0] if isinstance(it.get("rights"), list) else it.get("rights"),
            },
        })

    return out

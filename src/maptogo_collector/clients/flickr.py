from __future__ import annotations

import logging
from typing import Any

from .http import get_json
from ..config import settings

_log = logging.getLogger(__name__)

FLICKR_API = "https://www.flickr.com/services/rest/"


def _pick_url(photo: dict) -> str | None:
    for key in ("url_l", "url_c", "url_o", "url_z", "url_m"):
        if photo.get(key):
            return photo[key]
    return None


def _build_attribution(photo: dict, license_name: str, license_url: str) -> str:
    title = (photo.get("title") or "").strip()
    owner = (photo.get("ownername") or "").strip()
    url = photo.get("photo_page") or ""
    parts = [p for p in [title, owner, license_name, license_url, url] if p]
    return " | ".join(parts)


async def _get_license_map() -> dict[str, dict[str, str]]:
    params = {
        "method": "flickr.photos.licenses.getInfo",
        "api_key": settings.FLICKR_API_KEY,
        "format": "json",
        "nojsoncallback": "1",
    }
    data = await get_json(FLICKR_API, params=params)
    items = (data.get("licenses") or {}).get("license") or []
    out: dict[str, dict[str, str]] = {}
    for it in items:
        lid = str(it.get("id"))
        out[lid] = {
            "name": it.get("name") or "",
            "url": it.get("url") or "",
        }
    return out


async def search_photos(query: str, per_page: int = 6, licenses: str | None = None) -> list[dict]:
    if not settings.FLICKR_API_KEY:
        return []

    params: dict[str, Any] = {
        "method": "flickr.photos.search",
        "api_key": settings.FLICKR_API_KEY,
        "text": query,
        "media": "photos",
        "safe_search": "1",
        "content_type": "1",
        "extras": "license,owner_name,url_l,url_c,url_o,url_z,url_m",
        "per_page": str(per_page),
        "format": "json",
        "nojsoncallback": "1",
        "sort": "relevance",
    }
    if licenses:
        params["license"] = licenses

    data = await get_json(FLICKR_API, params=params)
    photos = (data.get("photos") or {}).get("photo") or []
    if not photos:
        return []

    # Map license ids to names/urls
    try:
        lic_map = await _get_license_map()
    except Exception as exc:
        _log.warning("flickr.licenses.getInfo failed: %s", exc)
        lic_map = {}

    out = []
    for p in photos:
        url = _pick_url(p)
        if not url:
            continue
        lid = str(p.get("license") or "")
        lic = lic_map.get(lid) or {"name": "", "url": ""}
        photo_id = p.get("id")
        owner = p.get("owner")
        photo_page = ""
        if photo_id and owner:
            photo_page = f"https://www.flickr.com/photos/{owner}/{photo_id}"
        p["photo_page"] = photo_page
        out.append({
            "source": "flickr",
            "title": p.get("title") or p.get("id"),
            "url": url,
            "license": lic.get("name") or "",
            "mime": "",
            "attribution": _build_attribution(p, lic.get("name") or "", lic.get("url") or ""),
            "extra": {
                "owner": owner or "",
                "owner_name": p.get("ownername") or "",
                "license_id": lid,
                "license_url": lic.get("url") or "",
                "photo_page": photo_page,
            },
        })
    return out

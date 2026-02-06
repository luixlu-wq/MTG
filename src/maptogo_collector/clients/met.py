from __future__ import annotations

import logging

from .http import get_json

_log = logging.getLogger(__name__)

MET_SEARCH = "https://collectionapi.metmuseum.org/public/collection/v1/search"
MET_OBJECT = "https://collectionapi.metmuseum.org/public/collection/v1/objects/{id}"


def _build_attribution(item: dict) -> str:
    title = (item.get("title") or "").strip()
    artist = (item.get("artistDisplayName") or "").strip()
    credit = (item.get("creditLine") or "").strip()
    url = (item.get("objectURL") or "").strip()
    parts = [p for p in [title, artist, credit, url] if p]
    return " | ".join(parts)


async def search_images(query: str, per_page: int = 6) -> list[dict]:
    params = {"q": query, "hasImages": "true"}
    data = await get_json(MET_SEARCH, params=params)
    ids = data.get("objectIDs") or []
    if not ids:
        return []
    out = []
    for oid in ids[: per_page * 3]:
        try:
            obj = await get_json(MET_OBJECT.format(id=oid))
        except Exception as exc:
            _log.warning("met.object failed id=%s: %s", oid, exc)
            continue
        img = obj.get("primaryImageSmall") or obj.get("primaryImage") or ""
        if not img:
            continue
        out.append({
            "source": "met",
            "title": obj.get("title") or str(oid),
            "url": img,
            "license": "public_domain",
            "mime": "",
            "attribution": _build_attribution(obj),
            "extra": {
                "object_id": oid,
                "object_url": obj.get("objectURL") or "",
                "department": obj.get("department") or "",
                "artist": obj.get("artistDisplayName") or "",
                "credit_line": obj.get("creditLine") or "",
            },
        })
        if len(out) >= per_page:
            break
    return out

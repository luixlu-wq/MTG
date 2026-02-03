from __future__ import annotations

from typing import Any

from .http import get_json

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
WIKIDATA_ENTITY = "https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"


async def _search_entity(label: str, lang: str = "zh", limit: int = 5) -> list[dict]:
    params = {
        "action": "wbsearchentities",
        "format": "json",
        "language": lang,
        "search": label,
        "limit": str(limit),
    }
    data = await get_json(WIKIDATA_API, params=params)
    return data.get("search", []) or []


async def _fetch_entity(qid: str) -> dict | None:
    data = await get_json(WIKIDATA_ENTITY.format(qid=qid))
    entities = (data.get("entities") or {})
    return entities.get(qid)


def _claim_value(entity: dict, pid: str) -> Any | None:
    claims = (entity.get("claims") or {}).get(pid) or []
    if not claims:
        return None
    mainsnak = claims[0].get("mainsnak") or {}
    datavalue = mainsnak.get("datavalue") or {}
    return datavalue.get("value")


async def enrich_with_wikidata(spot_name: str, province: str | None = None) -> dict:
    # Basic label search in Chinese
    hits = await _search_entity(spot_name, lang="zh", limit=5)
    if not hits:
        return {}

    # Pick the first hit that looks like a place if possible
    qid = hits[0].get("id")
    for h in hits:
        desc = (h.get("description") or "").lower()
        if any(k in desc for k in ["景区", "公园", "景點", "風景", "旅游", "旅游景区", "旅游景點", "山", "湖", "寺", "博物馆"]):
            qid = h.get("id")
            break

    if not qid:
        return {}

    entity = await _fetch_entity(qid)
    if not entity:
        return {}

    labels = entity.get("labels") or {}
    descriptions = entity.get("descriptions") or {}
    sitelinks = entity.get("sitelinks") or {}

    coord = _claim_value(entity, "P625")
    website = _claim_value(entity, "P856")

    zh_label = (labels.get("zh") or {}).get("value") or spot_name
    en_label = (labels.get("en") or {}).get("value")
    zh_desc = (descriptions.get("zh") or {}).get("value")
    en_desc = (descriptions.get("en") or {}).get("value")

    wiki_zh = (sitelinks.get("zhwiki") or {}).get("title")
    wiki_en = (sitelinks.get("enwiki") or {}).get("title")

    out = {
        "wikidata_id": qid,
        "label_zh": zh_label,
        "label_en": en_label,
        "desc_zh": zh_desc,
        "desc_en": en_desc,
        "wiki_zh": wiki_zh,
        "wiki_en": wiki_en,
        "official_website": website,
    }

    if coord and isinstance(coord, dict):
        out["coord"] = {"lat": coord.get("latitude"), "lon": coord.get("longitude")}

    # Soft province hint
    if province and isinstance(province, str):
        out["province_hint"] = province

    return out

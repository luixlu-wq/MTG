from .hash import stable_fingerprint


def spot_key_fingerprint(name: str, province: str | None, listed_year: int | None) -> str:
    return stable_fingerprint({
        "name": name.strip(),
        "province": (province or "").strip(),
        "listed_year": listed_year
    })


def spot_content_fingerprint(
    base_fp: str,
    wiki: dict | None,
    geo_raw: dict | None,
    media_items: list[dict] | None
) -> str:
    wiki_sig = {}
    if wiki:
        wiki_sig = {
            "wiki_title": wiki.get("wiki_title"),
            "short_intro": wiki.get("short_intro"),
            "highlights": wiki.get("highlights") or [],
            "full_extract": (wiki.get("full_extract") or "")[:2000],
        }

    geo_sig = {}
    if geo_raw:
        osm = (geo_raw.get("osm") or {})
        geo_sig = {
            "lat": geo_raw.get("lat"),
            "lon": geo_raw.get("lon"),
            "osm_type": osm.get("type"),
            "osm_id": osm.get("id"),
        }

    media_sig = []
    for m in (media_items or []):
        media_sig.append({
            "source": m.get("source"),
            "title": m.get("title"),
            "url": m.get("url"),
            "license": m.get("license"),
            "mime": m.get("mime"),
        })

    return stable_fingerprint({
        "base": base_fp,
        "wiki": wiki_sig,
        "geo": geo_sig,
        "media": media_sig,
    })

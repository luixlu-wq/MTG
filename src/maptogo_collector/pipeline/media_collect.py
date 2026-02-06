import json
import os

import logging

from ..clients.commons import search_files, file_infos, search_categories, category_files
from ..clients.openverse import search_images
from ..clients.flickr import search_photos
from ..clients.europeana import search_images as europeana_search
from ..clients.nasa import search_images as nasa_search
from ..clients.met import search_images as met_search
from ..config import settings
from ..utils.validate import validate_spot_record
from ..utils.fingerprint import spot_key_fingerprint, spot_content_fingerprint


def _uniq_by_url(items: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for it in items:
        url = it.get("url")
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(it)
    return out


def _commons_attribution(item: dict) -> str:
    extra = item.get("extra") or {}
    artist = (extra.get("artist") or "").strip()
    credit = (extra.get("credit") or "").strip()
    license_name = (item.get("license") or "").strip()
    title = (item.get("title") or "").strip()
    url = (extra.get("original_url") or item.get("url") or "").strip()
    parts = [p for p in [title, artist, credit, license_name, url] if p]
    return " | ".join(parts)


def _openverse_attribution(item: dict) -> str:
    title = (item.get("title") or "").strip()
    creator = (item.get("creator") or "").strip()
    license_name = (item.get("license") or "").strip()
    license_url = (item.get("license_url") or "").strip()
    url = (item.get("url") or "").strip()
    parts = [p for p in [title, creator, license_name, license_url, url] if p]
    return " | ".join(parts)


def _has_min_attribution(item: dict) -> bool:
    if item.get("source") == "openverse":
        extra = item.get("extra") or {}
        return bool((item.get("license") or "").strip()) and (
            (extra.get("creator") or "").strip()
            or (item.get("attribution") or "").strip()
        )
    if item.get("source") == "wikimedia_commons":
        extra = item.get("extra") or {}
        return bool((item.get("license") or "").strip()) and (
            (extra.get("artist") or "").strip()
            or (extra.get("credit") or "").strip()
            or (item.get("attribution") or "").strip()
        )
    return True


def _media_sources() -> set[str]:
    raw = (settings.MEDIA_SOURCES or "").strip()
    if not raw:
        return {"commons", "openverse"}
    return {p.strip().lower() for p in raw.replace(";", ",").split(",") if p.strip()}


async def collect_media_for_spot(name: str, per_source: int = 6) -> list[dict]:
    sources = _media_sources()
    commons_items: list[dict] = []
    openverse_items: list[dict] = []
    flickr_items: list[dict] = []
    europeana_items: list[dict] = []
    nasa_items: list[dict] = []
    met_items: list[dict] = []
    log = logging.getLogger(__name__)

    # Wikimedia Commons
    if "commons" in sources:
        commons_titles = await search_files(name, limit=per_source * 2)
        # Try category search to improve hit rate
        if not commons_titles:
            cats = await search_categories(name, limit=3)
            for cat in cats:
                commons_titles.extend(await category_files(cat, limit=per_source))
        commons_items = await file_infos(commons_titles)
        for it in commons_items:
            it["attribution"] = _commons_attribution(it)

    # Openverse
    if "openverse" in sources:
        try:
            ov_results = await search_images(name, per_page=per_source)
        except Exception as exc:
            log.warning("openverse.search failed name=%s: %s", name, exc)
            ov_results = []
        for it in ov_results:
            url = it.get("url") or it.get("thumbnail") or ""
            if not url:
                continue
            openverse_items.append({
                "source": "openverse",
                "title": it.get("title") or it.get("id"),
                "url": url,
                "license": it.get("license") or "",
                "mime": it.get("mime_type") or "",
                "attribution": _openverse_attribution(it),
                "extra": {
                    "creator": it.get("creator") or "",
                    "creator_url": it.get("creator_url") or "",
                    "license_url": it.get("license_url") or "",
                    "source": it.get("source") or "",
                    "foreign_landing_url": it.get("foreign_landing_url") or "",
                },
            })

    # Flickr (CC/PD licenses only)
    if "flickr" in sources:
        try:
            flickr_items = await search_photos(name, per_page=per_source, licenses=settings.FLICKR_LICENSES)
        except Exception as exc:
            log.warning("flickr.search failed name=%s: %s", name, exc)
            flickr_items = []

    # Europeana (requires API key)
    if "europeana" in sources:
        try:
            europeana_items = await europeana_search(
                name,
                per_page=per_source,
                reusability=settings.EUROPEANA_REUSABILITY or "open",
            )
        except Exception as exc:
            log.warning("europeana.search failed name=%s: %s", name, exc)
            europeana_items = []

    # NASA (public domain)
    if "nasa" in sources:
        try:
            nasa_items = await nasa_search(name, per_page=per_source)
        except Exception as exc:
            log.warning("nasa.search failed name=%s: %s", name, exc)
            nasa_items = []

    # The Met (public domain)
    if "met" in sources:
        try:
            met_items = await met_search(name, per_page=per_source)
        except Exception as exc:
            log.warning("met.search failed name=%s: %s", name, exc)
            met_items = []

    merged = _uniq_by_url(commons_items + openverse_items + flickr_items + europeana_items + nasa_items + met_items)
    return merged[: per_source * 2]


async def collect_media(
    spots_in: str,
    spots_out: str,
    max_spots: int = 0,
    per_source: int = 6,
    min_attribution: bool = False,
    refresh_fingerprint: bool = True,
) -> dict:
    os.makedirs(os.path.dirname(spots_out), exist_ok=True)
    if os.path.exists(spots_out):
        os.remove(spots_out)

    total = 0
    updated = 0

    with open(spots_in, "r", encoding="utf-8") as f_in, open(spots_out, "a", encoding="utf-8") as f_out:
        for line in f_in:
            if not line.strip():
                continue
            total += 1
            if max_spots and total > max_spots:
                break

            spot = json.loads(line)
            name = (spot.get("name") or "").strip()
            if not name:
                continue

            media = spot.get("media") or []
            new_items = await collect_media_for_spot(name, per_source=per_source)
            if new_items:
                media = _uniq_by_url(media + new_items)
                if min_attribution:
                    media = [m for m in media if _has_min_attribution(m)]
                spot["media"] = media
                updated += 1

            if refresh_fingerprint:
                base_fp = spot_key_fingerprint(spot.get("name") or "", spot.get("province"), spot.get("listed_year"))
                spot["fingerprint"] = base_fp
                spot["content_fingerprint"] = spot_content_fingerprint(
                    base_fp,
                    spot.get("text_zh"),
                    {"lat": (spot.get("geo") or {}).get("lat"), "lon": (spot.get("geo") or {}).get("lon")},
                    spot.get("media") or [],
                )

            spot, errors = validate_spot_record(spot)
            if errors:
                continue

            f_out.write(json.dumps(spot, ensure_ascii=False) + "\n")

    return {"total": total, "updated": updated, "out": spots_out}

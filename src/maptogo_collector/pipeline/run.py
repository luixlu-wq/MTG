from __future__ import annotations

import os
from datetime import datetime, timezone

from ..config import settings
from ..storage import ensure_dirs, append_jsonl
from ..db import init_db, upsert_spot, upsert_media, existing_media_local_paths, get_spot_content_fingerprint

from ..clients.mct_5a import fetch_mct_5a_list
from ..clients.wikipedia_zh import enrich_with_wikipedia_zh
from ..clients.overpass import geocode_best, nearby_pois
from ..clients.commons import search_files, file_infos, download as commons_download
from ..clients.pexels import search_videos, download_video
from ..clients.tripcom_travel_guide import fetch_tripcom_attraction_by_url

from ..utils.normalize_cn import normalize_province
from ..utils.fingerprint import spot_key_fingerprint, spot_content_fingerprint
from ..utils.tripcom_urls import load_tripcom_url_map, get_tripcom_url_for_spot


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _touch(path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("")


async def run_all(force: bool = False):
    ensure_dirs()
    init_db()

    out_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    if force and os.path.exists(out_jsonl):
        os.remove(out_jsonl)
    _touch(out_jsonl)

    # Trip.com URL map (optional)
    tripcom_map_path = os.path.join(settings.DATA_DIR, "raw", "tripcom_urls.json")
    tripcom_url_map = load_tripcom_url_map(tripcom_map_path)

    spots = await fetch_mct_5a_list()
    if settings.MAX_SPOTS and len(spots) > settings.MAX_SPOTS:
        spots = spots[: settings.MAX_SPOTS]

    commons_dir = os.path.join(settings.DATA_DIR, "media", "commons")
    pexels_dir = os.path.join(settings.DATA_DIR, "media", "pexels")

    written = 0
    skipped_unchanged = 0

    for s in spots:
        prov = normalize_province(s.province)
        spot_id = f"mct_5a:{(prov or 'unknown')}:{s.name}"
        base_fp = spot_key_fingerprint(s.name, prov, s.year)

        record = {
            "id": spot_id,
            "name": s.name,
            "province": prov,
            "grade": "5A",
            "listed_year": s.year,
            "fingerprint": base_fp,
            "updated_at": utc_now_iso(),
            "sources": {"mct": {"url": s.source_url}},
            "text_zh": {},
            "pois": [],
            "media": [],
        }

        # Wikipedia zh
        wiki_zh = await enrich_with_wikipedia_zh(s.name)
        record["text_zh"].update(wiki_zh)
        if wiki_zh:
            record["sources"]["wikipedia_zh"] = {"title": wiki_zh.get("wiki_title")}

        # Geo + POIs
        geo_raw = await geocode_best(s.name, province=prov)
        if geo_raw:
            record["geo"] = {
                "lat": geo_raw["lat"],
                "lon": geo_raw["lon"],
                "confidence": geo_raw["confidence"],
                "source": geo_raw["source"],
            }
            record["sources"]["osm"] = geo_raw.get("osm", {})
            record["sources"]["geo_alternatives"] = geo_raw.get("alternatives", [])
            record["pois"] = await nearby_pois(geo_raw["lat"], geo_raw["lon"], radius=2000)

        # Media (Commons + optional Pexels)
        titles = await search_files(s.name, limit=8)
        infos = await file_infos(titles)

        media_items = []
        existing_paths = existing_media_local_paths(spot_id)

        for it in infos:
            local = None
            if it.get("title"):
                fn = it["title"].split(":", 1)[-1]
                for p in existing_paths:
                    if p and p.endswith(fn):
                        local = p
                        break
            if local is None:
                local = await commons_download(it, commons_dir)
            it["local_path"] = local
            media_items.append(it)

        if settings.PEXELS_API_KEY:
            vids = await search_videos(s.name, per_page=3)
            for v in vids:
                v["local_path"] = await download_video(v, pexels_dir)
                media_items.append(v)

        record["media"] = media_items

        # Trip.com enrichment (only if you provide URL mapping)
        trip_url = get_tripcom_url_for_spot(tripcom_url_map, s.name)
        if trip_url:
            trip = await fetch_tripcom_attraction_by_url(trip_url)
            record["sources"]["tripcom"] = {"url": trip_url}

            # Merge into text_zh for training/RAG
            # (Keep keys stable so content fingerprint works)
            record["text_zh"]["tripcom_title"] = trip.get("title")
            record["text_zh"]["tripcom_intro"] = trip.get("intro")
            record["text_zh"]["tripcom_opening_hours"] = trip.get("opening_hours")
            record["text_zh"]["tripcom_ticket_info"] = trip.get("ticket_info")
            record["text_zh"]["tripcom_rating"] = trip.get("rating")
            record["text_zh"]["tripcom_review_count"] = trip.get("review_count")
            record["text_zh"]["tripcom_highlights"] = trip.get("highlights") or []
            record["text_zh"]["tripcom_address"] = trip.get("address")

        # Content fingerprint (base + wiki + geo + media + tripcom text fields)
        content_fp = spot_content_fingerprint(base_fp, record.get("text_zh"), geo_raw, record.get("media"))
        record["content_fingerprint"] = content_fp

        old_content_fp = get_spot_content_fingerprint(spot_id)
        if (not force) and old_content_fp == content_fp:
            skipped_unchanged += 1
            continue

        upsert_spot(record)
        upsert_media(record["id"], record["media"])
        append_jsonl(out_jsonl, record)
        written += 1

    print(f"[crawl] fetched_spots={len(spots)} written={written} skipped_unchanged={skipped_unchanged} tripcom_urls={len(tripcom_url_map)}")
    return out_jsonl

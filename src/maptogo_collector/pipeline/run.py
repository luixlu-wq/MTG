from __future__ import annotations

import os
import logging
from datetime import datetime, timezone
import json
import re

from ..config import settings
from ..storage import ensure_dirs, append_jsonl
from ..db import init_db, upsert_spot, upsert_media, existing_media_local_paths, get_spot_content_fingerprint

from ..clients.mct_5a import fetch_mct_5a_list
from ..clients.wikipedia_zh import enrich_with_wikipedia_zh
from ..clients.overpass import geocode_best, nearby_pois
from ..clients.commons import search_files, file_infos, download as commons_download
from ..clients.pexels import search_videos, download_video
from ..clients.tripcom_travel_guide import fetch_tripcom_attraction_by_url
from ..clients.wikidata import enrich_with_wikidata

from ..utils.normalize_cn import normalize_province
from ..utils.fingerprint import spot_key_fingerprint, spot_content_fingerprint
from ..utils.tripcom_urls import load_tripcom_url_map, get_tripcom_url_for_spot
from ..utils.validate import validate_spot_record
from ..utils.logistics import derive_logistics_from_pois
from ..providers import GovProvider


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _touch(path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("")


_WKT_POINT_RE = re.compile(r"Point\(([-\d.]+)\s+([-\d.]+)\)")


def _parse_wkt_point(wkt: str | None) -> tuple[float, float] | None:
    if not wkt:
        return None
    m = _WKT_POINT_RE.search(wkt)
    if not m:
        return None
    lon = float(m.group(1))
    lat = float(m.group(2))
    return lat, lon


def _load_wikidata_batch(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    out = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            name = (row.get("spot_name") or "").strip()
            result = row.get("result") or {}
            if name and result:
                out[name] = result
    return out


async def run_all(force: bool = False, skip_osm: bool = False):
    ensure_dirs()
    init_db()
    logging.getLogger(__name__).info("crawl_start skip_osm=%s force=%s", skip_osm, force)

    out_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    if os.path.exists(out_jsonl):
        os.remove(out_jsonl)
    _touch(out_jsonl)

    # Trip.com URL map (optional)
    tripcom_map_path = os.path.join(settings.DATA_DIR, "raw", "tripcom_urls.json")
    tripcom_url_map = load_tripcom_url_map(tripcom_map_path)
    wikidata_batch_path = os.path.join(settings.DATA_DIR, "raw", "wikidata_batch.jsonl")
    wikidata_batch_map = _load_wikidata_batch(wikidata_batch_path)
    providers = [GovProvider()]

    spots = await fetch_mct_5a_list()
    if settings.MAX_SPOTS and len(spots) > settings.MAX_SPOTS:
        logging.getLogger(__name__).info("max_spots applied=%s total=%s", settings.MAX_SPOTS, len(spots))
        spots = spots[: settings.MAX_SPOTS]

    commons_dir = os.path.join(settings.DATA_DIR, "media", "commons")
    pexels_dir = os.path.join(settings.DATA_DIR, "media", "pexels")

    written = 0
    skipped_unchanged = 0
    invalid = 0
    osm_skip_logged = False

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

        # Wikidata (labels/desc/website/coords)
        wikidata = await enrich_with_wikidata(s.name, province=prov)
        if wikidata:
            record["sources"]["wikidata"] = {
                "id": wikidata.get("wikidata_id"),
                "label_zh": wikidata.get("label_zh"),
                "label_en": wikidata.get("label_en"),
                "wiki_zh": wikidata.get("wiki_zh"),
                "wiki_en": wikidata.get("wiki_en"),
                "official_website": wikidata.get("official_website"),
            }
            if wikidata.get("desc_zh"):
                record["text_zh"]["wikidata_desc"] = wikidata.get("desc_zh")
            if wikidata.get("official_website"):
                record["text_zh"]["wikidata_website"] = wikidata.get("official_website")
                record["text_zh"]["wikidata_official_website"] = wikidata.get("official_website")
            details = record["text_zh"].get("details") or {}
            details["wikidata"] = {
                "id": wikidata.get("wikidata_id"),
                "label_zh": wikidata.get("label_zh"),
                "label_en": wikidata.get("label_en"),
                "wiki_zh": wikidata.get("wiki_zh"),
                "wiki_en": wikidata.get("wiki_en"),
                "official_website": wikidata.get("official_website"),
                "desc_zh": wikidata.get("desc_zh"),
                "desc_en": wikidata.get("desc_en"),
            }
            record["text_zh"]["details"] = details

        # Wikidata SPARQL batch (optional) for richer fields
        wd = wikidata_batch_map.get(s.name)
        if wd:
            sources = record.get("sources") or {}
            sources["wikidata_sparql"] = {
                "qid": wd.get("qid"),
                "label": wd.get("label"),
                "official_website": wd.get("official_website"),
                "article_zh": wd.get("article_zh"),
                "article_en": wd.get("article_en"),
                "heritage": wd.get("heritage") or [],
                "admin": wd.get("admin") or [],
                "part_of": wd.get("part_of") or [],
                "country": wd.get("country") or [],
                "inception": wd.get("inception") or [],
            }
            record["sources"] = sources

            details = record["text_zh"].get("details") or {}
            details_wd = details.get("wikidata") or {}
            for key in ("heritage", "admin", "part_of", "country", "inception"):
                if wd.get(key):
                    details_wd[key] = wd.get(key)
            if wd.get("official_website"):
                record["text_zh"]["wikidata_website"] = wd.get("official_website")
                record["text_zh"]["wikidata_official_website"] = wd.get("official_website")
            if wd.get("article_zh"):
                record["text_zh"]["wikidata_wiki_zh"] = wd.get("article_zh")
            if wd.get("article_en"):
                record["text_zh"]["wikidata_wiki_en"] = wd.get("article_en")
            details["wikidata"] = details_wd
            record["text_zh"]["details"] = details

            if not record.get("geo") and wd.get("coord"):
                parsed = _parse_wkt_point(wd.get("coord"))
                if parsed:
                    lat, lon = parsed
                    record["geo"] = {"lat": lat, "lon": lon, "confidence": 0.45, "source": "wikidata_sparql"}

        # Provider adapters (government/open data)
        for p in providers:
            updates = await p.enrich(record)
            if not updates:
                continue
            if "sources" in updates:
                src = record.get("sources") or {}
                src.update(updates["sources"] or {})
                record["sources"] = src
            if "text_zh" in updates:
                tz = record.get("text_zh") or {}
                details = tz.get("details") or {}
                new_details = (updates.get("text_zh") or {}).get("details") or {}
                for k, v in new_details.items():
                    if not details.get(k):
                        details[k] = v
                    else:
                        for item in v:
                            if item not in details[k]:
                                details[k].append(item)
                        details[k] = details[k][:3]
                tz["details"] = details
                record["text_zh"] = tz

        # Geo + POIs
        geo_raw = None
        if skip_osm:
            if not osm_skip_logged:
                logging.getLogger(__name__).info("osm_skip enabled (Overpass disabled)")
                osm_skip_logged = True
        else:
            try:
                geo_raw = await geocode_best(s.name, province=prov)
            except Exception as exc:
                logging.getLogger(__name__).warning("overpass.geocode_best failed; continuing without OSM geo: %s", exc)
                geo_raw = None
            if geo_raw:
                record["geo"] = {
                    "lat": geo_raw["lat"],
                    "lon": geo_raw["lon"],
                    "confidence": geo_raw["confidence"],
                    "source": geo_raw["source"],
                }
                record["sources"]["osm"] = geo_raw.get("osm", {})
                record["sources"]["geo_alternatives"] = geo_raw.get("alternatives", [])
                try:
                    record["pois"] = await nearby_pois(geo_raw["lat"], geo_raw["lon"], radius=2000)
                except Exception as exc:
                    logging.getLogger(__name__).warning("overpass.nearby_pois failed; continuing without POIs: %s", exc)
                    record["pois"] = []
                details = record["text_zh"].get("details") or {}
                if not details.get("logistics"):
                    details["logistics"] = derive_logistics_from_pois(record["pois"])
                record["text_zh"]["details"] = details

        if (not record.get("geo")) and wikidata and wikidata.get("coord"):
            record["geo"] = {
                "lat": wikidata["coord"].get("lat"),
                "lon": wikidata["coord"].get("lon"),
                "confidence": 0.5,
                "source": "wikidata",
            }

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
            if trip.get("error"):
                record["sources"]["tripcom"] = {"url": trip_url, "error": trip.get("error"), "status": trip.get("status")}
            else:
                record["sources"]["tripcom"] = {"url": trip_url}

            if not trip.get("error"):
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

        record, errors = validate_spot_record(record)
        if errors:
            invalid += 1
            continue

        old_content_fp = get_spot_content_fingerprint(spot_id)
        if (not force) and old_content_fp == content_fp:
            append_jsonl(out_jsonl, record)
            skipped_unchanged += 1
            continue

        upsert_spot(record)
        upsert_media(record["id"], record["media"])
        append_jsonl(out_jsonl, record)
        written += 1

    print(f"[crawl] fetched_spots={len(spots)} written={written} skipped_unchanged={skipped_unchanged} invalid={invalid} tripcom_urls={len(tripcom_url_map)}")
    return out_jsonl

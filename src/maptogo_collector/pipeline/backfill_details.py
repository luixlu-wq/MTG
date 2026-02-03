import json
import os
import re

from ..utils.validate import validate_spot_record
from ..utils.fingerprint import spot_key_fingerprint, spot_content_fingerprint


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


def backfill_details_from_wikidata(
    spots_in: str,
    wikidata_batch: str,
    spots_out: str,
    refresh_fingerprint: bool = True,
) -> dict:
    os.makedirs(os.path.dirname(spots_out), exist_ok=True)
    if os.path.exists(spots_out):
        os.remove(spots_out)

    wd_map = _load_wikidata_batch(wikidata_batch)
    total = 0
    updated = 0

    with open(spots_in, "r", encoding="utf-8") as f_in, open(spots_out, "a", encoding="utf-8") as f_out:
        for line in f_in:
            line = line.strip()
            if not line:
                continue
            total += 1
            spot = json.loads(line)
            name = (spot.get("name") or "").strip()
            wd = wd_map.get(name)

            text_zh = spot.get("text_zh") or {}
            details = text_zh.get("details") or {}
            details.setdefault("history", [])
            details.setdefault("culture", [])
            details.setdefault("logistics", [])
            details.setdefault("mythology", [])

            if wd:
                details_wd = details.get("wikidata") or {}
                for key in ("heritage", "admin", "part_of", "country", "inception"):
                    if wd.get(key):
                        details_wd[key] = wd.get(key)
                if wd.get("official_website"):
                    text_zh["wikidata_website"] = wd.get("official_website")
                    text_zh["wikidata_official_website"] = wd.get("official_website")
                if wd.get("article_zh"):
                    text_zh["wikidata_wiki_zh"] = wd.get("article_zh")
                if wd.get("article_en"):
                    text_zh["wikidata_wiki_en"] = wd.get("article_en")
                details["wikidata"] = details_wd

                if not spot.get("geo") and wd.get("coord"):
                    parsed = _parse_wkt_point(wd.get("coord"))
                    if parsed:
                        lat, lon = parsed
                        spot["geo"] = {"lat": lat, "lon": lon, "confidence": 0.45, "source": "wikidata_sparql"}

                updated += 1

            text_zh["details"] = details
            spot["text_zh"] = text_zh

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

import json
import os

from ..clients.wikipedia_zh import extract_details_from_extract
from ..utils.validate import validate_spot_record
from ..utils.fingerprint import spot_key_fingerprint, spot_content_fingerprint


def backfill_details_from_wikipedia(
    spots_in: str,
    spots_out: str,
    refresh_fingerprint: bool = True,
) -> dict:
    os.makedirs(os.path.dirname(spots_out), exist_ok=True)
    if os.path.exists(spots_out):
        os.remove(spots_out)

    total = 0
    updated = 0

    with open(spots_in, "r", encoding="utf-8") as f_in, open(spots_out, "a", encoding="utf-8") as f_out:
        for line in f_in:
            line = line.strip()
            if not line:
                continue
            total += 1
            spot = json.loads(line)
            text_zh = spot.get("text_zh") or {}
            extract = text_zh.get("full_extract") or ""
            if extract:
                details = extract_details_from_extract(extract)
                if details:
                    cur = text_zh.get("details") or {}
                    for k, v in details.items():
                        if not cur.get(k):
                            cur[k] = v
                    text_zh["details"] = cur
                    spot["text_zh"] = text_zh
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

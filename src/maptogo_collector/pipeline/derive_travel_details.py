import json
import os

from ..utils.validate import validate_spot_record
from ..utils.fingerprint import spot_key_fingerprint, spot_content_fingerprint
from ..utils.route_builder import build_travel_details


def derive_travel_details(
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
            details = text_zh.get("details") or {}

            travel = build_travel_details(spot)
            if travel:
                details.update(travel)
                text_zh["details"] = details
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

import json
import os


def backfill_wikidata_official_website(spots_in: str, spots_out: str) -> dict:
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
            if "wikidata_official_website" not in text_zh and text_zh.get("wikidata_website"):
                text_zh["wikidata_official_website"] = text_zh.get("wikidata_website")
                spot["text_zh"] = text_zh
                updated += 1
            f_out.write(json.dumps(spot, ensure_ascii=False) + "\n")

    return {"total": total, "updated": updated, "out": spots_out}

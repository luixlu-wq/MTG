import json
import os
from datetime import datetime, timezone

from ..clients.wikidata_sparql import query_by_label_zh
from ..config import settings


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_spot_names(spots_jsonl: str) -> list[str]:
    names = []
    with open(spots_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            spot = json.loads(line)
            name = (spot.get("name") or "").strip()
            if name:
                names.append(name)
    return names


def _extract_first(binding: dict, key: str) -> str | None:
    val = binding.get(key) or {}
    return val.get("value")


def _split_pipe(val: str | None) -> list[str]:
    if not val:
        return []
    return [v for v in (x.strip() for x in val.split("|")) if v]


def _parse_wikidata_response(data: dict) -> dict | None:
    bindings = (data.get("results") or {}).get("bindings") or []
    if not bindings:
        return None
    b = bindings[0]
    item_uri = _extract_first(b, "item")
    if not item_uri:
        return None
    qid = item_uri.rsplit("/", 1)[-1]
    return {
        "qid": qid,
        "item_uri": item_uri,
        "label": _extract_first(b, "itemLabel"),
        "coord": _extract_first(b, "coord"),
        "official_website": _extract_first(b, "officialWebsite"),
        "article_zh": _extract_first(b, "articleZh"),
        "article_en": _extract_first(b, "articleEn"),
        "heritage": _split_pipe(_extract_first(b, "heritageLabels")),
        "admin": _split_pipe(_extract_first(b, "adminLabels")),
        "part_of": _split_pipe(_extract_first(b, "partOfLabels")),
        "country": _split_pipe(_extract_first(b, "countryLabels")),
        "inception": _split_pipe(_extract_first(b, "inception")),
    }


async def batch_wikidata_by_label(
    max_spots: int = 0,
    out_path: str | None = None,
) -> dict:
    spots_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    out_path = out_path or os.path.join(settings.DATA_DIR, "raw", "wikidata_batch.jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    names = _load_spot_names(spots_jsonl)
    if max_spots:
        names = names[:max_spots]

    if os.path.exists(out_path):
        os.remove(out_path)

    written = 0
    with open(out_path, "a", encoding="utf-8") as f:
        for name in names:
            data = await query_by_label_zh(name)
            parsed = _parse_wikidata_response(data)
            payload = {
                "spot_name": name,
                "fetched_at": _utc_now_iso(),
                "result": parsed,
            }
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
            written += 1

    return {"spots": len(names), "written": written, "out": out_path}

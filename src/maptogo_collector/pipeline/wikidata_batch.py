import json
import os
import logging
import re
from datetime import datetime, timezone

from ..clients.wikidata_sparql import query_by_label_zh
from ..clients.wikidata import enrich_with_wikidata
from ..config import settings

_log = logging.getLogger(__name__)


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


def _name_variants(name: str) -> list[str]:
    name = (name or "").strip()
    if not name:
        return []
    variants = [name]
    # Remove bracketed suffixes like "(AAA)" or "（AAA）"
    name2 = re.sub(r"[\(\（].*?[\)\）]", "", name).strip()
    if name2 and name2 not in variants:
        variants.append(name2)
    # Strip common scenic suffixes
    suffixes = [
        "风景名胜区", "风景区", "旅游景区", "旅游区", "景区", "景点",
        "旅游度假区", "度假区", "生态旅游区", "文化旅游区", "自然保护区",
    ]
    for base in list(variants):
        for suf in suffixes:
            if base.endswith(suf):
                trimmed = base[: -len(suf)].strip()
                if trimmed and trimmed not in variants:
                    variants.append(trimmed)
    return variants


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
    if not settings.WIKIDATA_BATCH_ENABLED:
        _log.info("wikidata_batch disabled; skipping")
        return {"spots": 0, "written": 0, "out": out_path or ""}
    spots_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    out_path = out_path or os.path.join(settings.DATA_DIR, "raw", "wikidata_batch.jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    names = _load_spot_names(spots_jsonl)
    if max_spots:
        names = names[:max_spots]

    if os.path.exists(out_path):
        os.remove(out_path)

    written = 0
    sparql_ok = 0
    api_ok = 0
    empty = 0
    with open(out_path, "a", encoding="utf-8") as f:
        for name in names:
            parsed = None
            for cand in _name_variants(name):
                try:
                    data = await query_by_label_zh(cand)
                except Exception as exc:
                    _log.warning("wikidata_batch error name=%s cand=%s: %s", name, cand, exc)
                    data = {}
                parsed = _parse_wikidata_response(data)
                if parsed:
                    if cand != name:
                        parsed["source"] = "sparql_loose_variant"
                    sparql_ok += 1
                    break
                # SPARQL is strict; fall back to Wikidata API search if empty.
                try:
                    api = await enrich_with_wikidata(cand)
                except Exception as exc:
                    _log.warning("wikidata_api error name=%s cand=%s: %s", name, cand, exc)
                    api = {}
                if api:
                    parsed = {
                        "qid": api.get("wikidata_id"),
                        "item_uri": f"https://www.wikidata.org/entity/{api.get('wikidata_id')}" if api.get("wikidata_id") else None,
                        "label": api.get("label_zh") or api.get("label_en"),
                        "coord": api.get("coord"),
                        "official_website": api.get("official_website"),
                        "article_zh": api.get("wiki_zh"),
                        "article_en": api.get("wiki_en"),
                        "heritage": [],
                        "admin": [],
                        "part_of": [],
                        "country": [],
                        "inception": [],
                        "source": "api_fallback_variant" if cand != name else "api_fallback",
                    }
                    api_ok += 1
                    break
            if not parsed:
                empty += 1
            payload = {
                "spot_name": name,
                "fetched_at": _utc_now_iso(),
                "result": parsed,
            }
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
            written += 1

    _log.info("wikidata_batch done total=%s written=%s sparql_ok=%s api_ok=%s empty=%s", len(names), written, sparql_ok, api_ok, empty)
    return {"spots": len(names), "written": written, "sparql_ok": sparql_ok, "api_ok": api_ok, "empty": empty, "out": out_path}

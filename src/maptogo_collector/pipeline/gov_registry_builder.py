import json
import os
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..config import settings
from ..clients.http import get_text, RateLimiter
from ..utils.gov_sources import is_allowed_gov_url


def _load_bureaus(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        return list(data.get("bureaus") or [])
    if isinstance(data, list):
        return data
    return []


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


async def build_gov_sources_registry(
    spots_jsonl: str,
    bureaus_path: str,
    out_path: str,
    max_spots: int = 0,
) -> dict:
    bureaus = _load_bureaus(bureaus_path)
    if not bureaus:
        return {"spots": 0, "out": out_path, "error": "missing_bureaus"}

    names = _load_spot_names(spots_jsonl)
    if max_spots:
        names = names[:max_spots]

    limiter = RateLimiter(settings.GOV_REQUESTS_PER_SEC)
    registry: dict[str, dict] = {}

    for b in bureaus:
        url = (b.get("url") or "").strip()
        if not url or not is_allowed_gov_url(url):
            continue
        try:
            await limiter.wait()
            html = await get_text(url)
        except Exception:
            continue
        soup = BeautifulSoup(html, "lxml")
        for a in soup.find_all("a"):
            text = (a.get_text() or "").strip()
            href = (a.get("href") or "").strip()
            if not text or not href:
                continue
            for name in names:
                if name in text:
                    full = urljoin(url, href)
                    if not is_allowed_gov_url(full):
                        continue
                    entry = registry.get(name) or {"urls": []}
                    if full not in entry["urls"]:
                        entry["urls"].append(full)
                    registry[name] = entry

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(registry, f, ensure_ascii=False, indent=2)

    return {"spots": len(names), "out": out_path, "bureaus": len(bureaus)}

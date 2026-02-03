import json
import os
from urllib.parse import urlparse

from ..config import settings


def _load_gov_sources() -> dict:
    path = settings.GOV_SOURCES_PATH
    if not path or not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, dict) else {}


def _allowed_domains() -> list[str]:
    raw = (settings.GOV_ALLOWED_DOMAINS or "").strip()
    if not raw:
        return []
    return [x.strip().lower() for x in raw.split(";") if x.strip()]


def is_allowed_gov_url(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    if not host:
        return False
    allow = _allowed_domains()
    if not allow:
        return True
    for token in allow:
        if token.startswith("~"):
            # substring match (legacy)
            if token[1:] in host:
                return True
            continue
        # strict suffix match
        if host == token or host.endswith("." + token):
            return True
    return False


def load_gov_sources_for_spot(spot_name: str) -> list[str]:
    data = _load_gov_sources()
    if not data:
        return []
    if spot_name in data:
        urls = data.get(spot_name) or {}
        return [u for u in (urls.get("urls") or []) if is_allowed_gov_url(u)]
    for k, v in data.items():
        if k and (k in spot_name or spot_name in k):
            return [u for u in ((v or {}).get("urls") or []) if is_allowed_gov_url(u)]
    return []

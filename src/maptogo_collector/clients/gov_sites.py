from __future__ import annotations

import re
import os
import json
from datetime import datetime, timezone
from bs4 import BeautifulSoup

from .http import get_text, RateLimiter
from ..config import settings


_SECTION_KEYS = {
    "history": ["历史", "沿革", "发展", "起源", "建于", "始建"],
    "culture": ["文化", "人文", "民俗", "传统", "宗教", "艺术", "建筑"],
    "logistics": ["交通", "门票", "开放时间", "游览", "路线", "到达", "参观"],
    "mythology": ["神话", "传说", "故事", "legend"],
}

_limiter = RateLimiter(settings.GOV_REQUESTS_PER_SEC)

def _log_error(url: str, error: str):
    path = settings.GOV_ERROR_LOG
    if not path:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    row = {
        "url": url,
        "error": error,
        "ts": datetime.now(timezone.utc).isoformat()
    }
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

def _normalize_text(text: str) -> list[str]:
    text = re.sub(r"\r\n|\r", "\n", text)
    text = re.sub(r"\n{2,}", "\n\n", text)
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    return paras


def extract_details_from_text(text: str) -> dict:
    paras = _normalize_text(text)
    details: dict[str, list[str]] = {"history": [], "culture": [], "logistics": [], "mythology": []}
    for p in paras:
        for key, kws in _SECTION_KEYS.items():
            if any(k in p for k in kws):
                if p not in details[key]:
                    details[key].append(p)
        if all(len(details[k]) >= 3 for k in details):
            break
    return {k: v[:3] for k, v in details.items() if v}


async def collect_details_from_urls(urls: list[str]) -> dict:
    merged: dict[str, list[str]] = {"history": [], "culture": [], "logistics": [], "mythology": []}
    for url in urls:
        try:
            await _limiter.wait()
            html = await get_text(url)
        except Exception:
            _log_error(url, "fetch_failed")
            continue
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text("\n")
        details = extract_details_from_text(text)
        for k, v in details.items():
            for item in v:
                if item not in merged[k]:
                    merged[k].append(item)
    return {k: v[:3] for k, v in merged.items() if v}

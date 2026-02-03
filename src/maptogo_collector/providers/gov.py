from __future__ import annotations

from ..utils.gov_sources import load_gov_sources_for_spot
from ..clients.gov_sites import collect_details_from_urls


class GovProvider:
    name = "gov_sources"

    async def enrich(self, record: dict) -> dict:
        spot_name = record.get("name") or ""
        urls = load_gov_sources_for_spot(spot_name)
        if not urls:
            return {}
        details = await collect_details_from_urls(urls)
        if not details:
            return {}
        return {
            "sources": {"gov_sources": {"urls": urls}},
            "text_zh": {"details": details},
        }

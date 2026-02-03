from __future__ import annotations

import httpx
from dataclasses import dataclass


@dataclass
class TripComPartnerConfig:
    base_url: str           # from Trip.com partner portal
    api_key: str            # or appKey
    api_secret: str         # or appSecret
    timeout_s: float = 30.0


class TripComPartnerAPI:
    """
    Partner API client scaffold.
    You must fill signing/auth based on the Trip.com Partner docs.
    """

    def __init__(self, cfg: TripComPartnerConfig):
        self.cfg = cfg

    def _headers(self) -> dict:
        # Replace with real header requirements from Trip.com docs
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _sign(self, payload: dict) -> dict:
        """
        Implement request signing here if required:
        - timestamp + nonce
        - HMAC signature
        - appKey/appSecret
        """
        # Placeholder: no-op
        return payload

    async def search_attractions(self, keyword: str, locale: str = "zh-CN") -> dict:
        """
        Replace path + request body with actual docs.
        """
        url = f"{self.cfg.base_url}/attraction/search"
        body = self._sign({"keyword": keyword, "locale": locale})

        async with httpx.AsyncClient(timeout=self.cfg.timeout_s, headers=self._headers()) as c:
            r = await c.post(url, json=body)
            r.raise_for_status()
            return r.json()

    async def get_attraction_detail(self, attraction_id: str, locale: str = "zh-CN") -> dict:
        """
        Replace path + request body with actual docs.
        """
        url = f"{self.cfg.base_url}/attraction/detail"
        body = self._sign({"id": attraction_id, "locale": locale})

        async with httpx.AsyncClient(timeout=self.cfg.timeout_s, headers=self._headers()) as c:
            r = await c.post(url, json=body)
            r.raise_for_status()
            return r.json()

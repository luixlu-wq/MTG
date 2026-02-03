from __future__ import annotations

from typing import Protocol


class ProviderAdapter(Protocol):
    name: str

    async def enrich(self, record: dict) -> dict:
        """Return updates to merge into record."""
        ...

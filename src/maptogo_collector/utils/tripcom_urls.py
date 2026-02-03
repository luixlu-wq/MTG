from __future__ import annotations

import json
import os
from typing import Optional


def load_tripcom_url_map(path: str) -> dict[str, str]:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Expect: {"景区名": "https://www.trip.com/travel-guide/attraction/...."}
    return {str(k).strip(): str(v).strip() for k, v in data.items() if k and v}


def get_tripcom_url_for_spot(url_map: dict[str, str], spot_name: str) -> Optional[str]:
    # exact match first
    if spot_name in url_map:
        return url_map[spot_name]
    # soft match
    for k, v in url_map.items():
        if k in spot_name or spot_name in k:
            return v
    return None

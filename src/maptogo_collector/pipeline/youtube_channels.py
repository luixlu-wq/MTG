import json
import os
from datetime import datetime, timezone

from ..config import settings
from ..clients.youtube import search_channels_with_details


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


async def discover_youtube_channels(
    max_spots: int = 0,
    channels_per_spot: int = 3,
    out_path: str | None = None,
) -> dict:
    spots_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    names = _load_spot_names(spots_jsonl)
    if max_spots:
        names = names[:max_spots]

    out_path = out_path or os.path.join(settings.DATA_DIR, "raw", "youtube_channels.jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    written = 0
    with open(out_path, "a", encoding="utf-8") as f:
        for name in names:
            query = f"{name} 官方 旅游 景区"
            items = await search_channels_with_details(
                api_key=settings.YOUTUBE_API_KEY,
                query=query,
                max_results=channels_per_spot,
                region_code=settings.YOUTUBE_REGION,
                relevance_language=settings.YOUTUBE_LANG,
            )
            payload = {
                "spot_name": name,
                "fetched_at": _utc_now_iso(),
                "items": items,
            }
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
            written += 1

    return {"spots": len(names), "written": written, "out": out_path}

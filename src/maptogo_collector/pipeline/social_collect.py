import json
import os
from datetime import datetime, timedelta, timezone

from ..config import settings
from ..clients.youtube import search_videos_with_details
from ..clients.tiktok import list_user_videos
from ..utils.social_registry import load_social_registry, get_registry_for_spot


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def _load_recent_youtube(path: str, ttl_days: int) -> dict:
    if not os.path.exists(path):
        return {}
    ttl = timedelta(days=max(ttl_days, 1))
    now = datetime.now(timezone.utc)
    recent = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            spot_name = row.get("spot_name")
            fetched_at = _parse_dt(row.get("fetched_at"))
            if not spot_name or not fetched_at:
                continue
            if now - fetched_at <= ttl:
                recent[spot_name] = True
    return recent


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


async def collect_social(
    max_spots: int = 0,
    youtube_per_spot: int = 3,
    out_dir: str | None = None,
) -> dict:
    out_dir = out_dir or os.path.join(settings.DATA_DIR, "raw", "social")
    os.makedirs(out_dir, exist_ok=True)

    spots_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    spot_names = _load_spot_names(spots_jsonl)
    if max_spots:
        spot_names = spot_names[:max_spots]

    results = {"youtube": 0, "tiktok": 0, "out_dir": out_dir}
    registry_path = os.path.join(settings.DATA_DIR, "raw", "social_registry.json")
    registry = load_social_registry(registry_path)

    # YouTube search (requires API key)
    if settings.YOUTUBE_API_KEY:
        out_path = os.path.join(out_dir, "youtube.jsonl")
        recent = _load_recent_youtube(out_path, settings.YOUTUBE_TTL_DAYS)
        with open(out_path, "a", encoding="utf-8") as f:
            for name in spot_names:
                if name in recent:
                    continue
                reg = get_registry_for_spot(registry, name)
                query = reg.get("youtube_query") or f"{name} 5A 景区"
                channel_id = reg.get("youtube_channel_id")
                items = await search_videos_with_details(
                    api_key=settings.YOUTUBE_API_KEY,
                    query=query,
                    max_results=youtube_per_spot,
                    region_code=settings.YOUTUBE_REGION,
                    relevance_language=settings.YOUTUBE_LANG,
                    channel_id=channel_id,
                )
                for it in items:
                    payload = {
                        "spot_name": name,
                        "source": "youtube",
                        "fetched_at": _utc_now_iso(),
                        "expires_at": (datetime.now(timezone.utc) + timedelta(days=settings.YOUTUBE_TTL_DAYS)).isoformat(),
                        "item": it,
                    }
                    f.write(json.dumps(payload, ensure_ascii=False) + "\n")
                    results["youtube"] += 1

    # TikTok Display API (only returns videos of the authorized user)
    if settings.TIKTOK_ACCESS_TOKEN:
        out_path = os.path.join(out_dir, "tiktok.jsonl")
        if os.path.exists(out_path):
            os.remove(out_path)
        data = await list_user_videos(settings.TIKTOK_ACCESS_TOKEN, max_count=20, cursor=0)
        with open(out_path, "a", encoding="utf-8") as f:
            payload = {
                "source": "tiktok_display_api",
                "fetched_at": _utc_now_iso(),
                "data": data,
            }
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
            results["tiktok"] += 1

    return results

import json
import os

from ..utils.social_registry import load_social_registry


def _load_youtube_channels(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rows.append(json.loads(line))
    return rows


def _pick_best_channel(items: list[dict]) -> dict | None:
    if not items:
        return None
    best = None
    best_subs = -1
    for it in items:
        stats = it.get("statistics") or {}
        subs = stats.get("subscriberCount")
        try:
            subs = int(subs) if subs is not None else 0
        except (TypeError, ValueError):
            subs = 0
        if subs > best_subs:
            best_subs = subs
            best = it
    return best


def update_social_registry_from_youtube(
    youtube_channels_jsonl: str,
    registry_path: str,
    dry_run: bool = False,
) -> dict:
    registry = load_social_registry(registry_path)
    rows = _load_youtube_channels(youtube_channels_jsonl)

    updated = 0
    for row in rows:
        spot_name = (row.get("spot_name") or "").strip()
        if not spot_name:
            continue
        items = row.get("items") or []
        best = _pick_best_channel(items)
        if not best:
            continue
        channel_id = (best.get("id") or "").strip()
        if not channel_id:
            continue
        entry = registry.get(spot_name) or {}
        if entry.get("youtube_channel_id") != channel_id:
            entry["youtube_channel_id"] = channel_id
            registry[spot_name] = entry
            updated += 1

    if not dry_run:
        os.makedirs(os.path.dirname(registry_path), exist_ok=True)
        with open(registry_path, "w", encoding="utf-8") as f:
            json.dump(registry, f, ensure_ascii=False, indent=2)

    return {"updated": updated, "registry": registry_path, "dry_run": dry_run}

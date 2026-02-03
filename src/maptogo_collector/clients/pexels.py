import httpx
from ..config import settings
from .http import get_bytes

PEXELS_API = "https://api.pexels.com/videos/search"


async def search_videos(query: str, per_page: int = 5) -> list[dict]:
    if not settings.PEXELS_API_KEY:
        return []
    headers = {"Authorization": settings.PEXELS_API_KEY, "User-Agent": settings.USER_AGENT}
    params = {"query": query, "per_page": per_page}
    async with httpx.AsyncClient(timeout=30.0, headers=headers) as c:
        r = await c.get(PEXELS_API, params=params)
        r.raise_for_status()
        data = r.json()

    out = []
    for v in data.get("videos", []):
        files = v.get("video_files") or []
        best = None
        for f in files:
            if f.get("quality") == "hd":
                best = f
                break
        best = best or (files[0] if files else None)
        if not best:
            continue
        out.append({
            "source": "pexels",
            "title": f"pexels_video_{v.get('id')}",
            "url": best.get("link"),
            "license": "Pexels License",
            "mime": best.get("file_type"),
            "extra": {"id": v.get("id"), "user": (v.get("user") or {}).get("name", "")}
        })
    return out


async def download_video(item: dict, out_dir: str) -> str | None:
    if not settings.PEXELS_DOWNLOAD:
        return None
    url = item.get("url")
    if not url:
        return None
    import os
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{item['title']}.mp4")
    if os.path.exists(path):
        return path
    content = await get_bytes(url)
    with open(path, "wb") as f:
        f.write(content)
    return path
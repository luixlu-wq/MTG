from __future__ import annotations

import httpx


TIKTOK_BASE = "https://open.tiktokapis.com/v2"


def build_oauth_url(
    client_key: str,
    redirect_uri: str,
    scope: str,
    state: str | None = None,
) -> str:
    state_q = f"&state={state}" if state else ""
    return (
        "https://www.tiktok.com/v2/auth/authorize/"
        f"?client_key={client_key}"
        f"&scope={scope}"
        f"&response_type=code"
        f"&redirect_uri={redirect_uri}"
        f"{state_q}"
    )


async def get_user_info(access_token: str) -> dict:
    url = f"{TIKTOK_BASE}/user/info/"
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"fields": "open_id,union_id,display_name,profile_deep_link,avatar_url"}
    async with httpx.AsyncClient(timeout=30.0, headers=headers) as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.json()


async def list_user_videos(
    access_token: str,
    max_count: int = 10,
    cursor: int = 0,
) -> dict:
    url = f"{TIKTOK_BASE}/video/list/"
    headers = {"Authorization": f"Bearer {access_token}"}
    payload = {
        "max_count": max_count,
        "cursor": cursor,
        "fields": "id,create_time,cover_image_url,share_url,title,video_description,duration,like_count,comment_count,view_count",
    }
    async with httpx.AsyncClient(timeout=30.0, headers=headers) as c:
        r = await c.post(url, json=payload)
        r.raise_for_status()
        return r.json()

from __future__ import annotations

from typing import Iterable

from .http import get_json


YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
YOUTUBE_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"


async def search_videos(
    api_key: str,
    query: str,
    max_results: int = 5,
    region_code: str | None = None,
    relevance_language: str | None = None,
    channel_id: str | None = None,
) -> list[dict]:
    params = {
        "key": api_key,
        "part": "snippet",
        "type": "video",
        "q": query,
        "maxResults": str(max_results),
        "safeSearch": "none",
    }
    if region_code:
        params["regionCode"] = region_code
    if relevance_language:
        params["relevanceLanguage"] = relevance_language
    if channel_id:
        params["channelId"] = channel_id
    data = await get_json(YOUTUBE_SEARCH_URL, params=params)
    return data.get("items", []) or []


async def fetch_video_details(
    api_key: str,
    video_ids: Iterable[str],
) -> list[dict]:
    ids = [v for v in video_ids if v]
    if not ids:
        return []
    params = {
        "key": api_key,
        "part": "snippet,contentDetails,statistics",
        "id": ",".join(ids),
        "maxResults": str(len(ids)),
    }
    data = await get_json(YOUTUBE_VIDEOS_URL, params=params)
    return data.get("items", []) or []


async def search_channels(
    api_key: str,
    query: str,
    max_results: int = 5,
    region_code: str | None = None,
    relevance_language: str | None = None,
) -> list[dict]:
    params = {
        "key": api_key,
        "part": "snippet",
        "type": "channel",
        "q": query,
        "maxResults": str(max_results),
        "safeSearch": "none",
    }
    if region_code:
        params["regionCode"] = region_code
    if relevance_language:
        params["relevanceLanguage"] = relevance_language
    data = await get_json(YOUTUBE_SEARCH_URL, params=params)
    return data.get("items", []) or []


async def fetch_channel_details(
    api_key: str,
    channel_ids: list[str],
) -> list[dict]:
    ids = [c for c in channel_ids if c]
    if not ids:
        return []
    params = {
        "key": api_key,
        "part": "snippet,statistics,contentDetails",
        "id": ",".join(ids),
        "maxResults": str(len(ids)),
    }
    data = await get_json(YOUTUBE_CHANNELS_URL, params=params)
    return data.get("items", []) or []


async def search_channels_with_details(
    api_key: str,
    query: str,
    max_results: int = 5,
    region_code: str | None = None,
    relevance_language: str | None = None,
) -> list[dict]:
    hits = await search_channels(
        api_key=api_key,
        query=query,
        max_results=max_results,
        region_code=region_code,
        relevance_language=relevance_language,
    )
    ids = [h.get("id", {}).get("channelId") for h in hits]
    details = await fetch_channel_details(api_key=api_key, channel_ids=ids)
    return details


async def search_videos_with_details(
    api_key: str,
    query: str,
    max_results: int = 5,
    region_code: str | None = None,
    relevance_language: str | None = None,
    channel_id: str | None = None,
) -> list[dict]:
    hits = await search_videos(
        api_key=api_key,
        query=query,
        max_results=max_results,
        region_code=region_code,
        relevance_language=relevance_language,
        channel_id=channel_id,
    )
    ids = [h.get("id", {}).get("videoId") for h in hits]
    details = await fetch_video_details(api_key=api_key, video_ids=ids)
    return details

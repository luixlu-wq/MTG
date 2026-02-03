import os
from typing import Iterable
import httpx

from .http import post_form, get_bytes
from ..config import settings


def _safe_filename(title: str) -> str:
    fn = title.split(":", 1)[-1]
    # keep extension, remove bad chars
    return "".join(ch for ch in fn if ch not in r'\/:*?"<>|')


def _is_good_image_mime(mime: str | None) -> bool:
    if not mime:
        return False
    mime = mime.lower().strip()
    return mime in {
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/webp",
        "image/gif",
        "image/tiff",
        "image/svg+xml",
        "image/avif",
    }


def _is_bad_ext(title: str) -> bool:
    t = title.lower()
    # Skip scanned doc / books / archives (not tourism photos)
    bad = [".djvu", ".pdf", ".zip", ".7z", ".rar", ".txt", ".xml", ".json", ".ogg", ".ogv"]
    return any(t.endswith(x) for x in bad)


async def search_files(query: str, limit: int = 10) -> list[str]:
    """
    Search for file pages on Commons by name.
    """
    payload = {
        "action": "query",
        "format": "json",
        "list": "search",
        "srsearch": f"file:{query}",
        "srlimit": str(limit),
    }
    data = await post_form(settings.COMMONS_API, payload)
    titles = [it["title"] for it in data.get("query", {}).get("search", [])]
    # Basic filter early
    titles = [t for t in titles if not _is_bad_ext(t)]
    return titles


async def file_infos(titles: list[str], thumb_width: int = 1600) -> list[dict]:
    """
    Get metadata + thumbnail URL (much less likely to 403, and smaller).
    """
    if not titles:
        return []

    payload = {
        "action": "query",
        "format": "json",
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": str(thumb_width),  # thumbnail
        "titles": "|".join(titles),
    }
    data = await post_form(settings.COMMONS_API, payload)
    pages = data.get("query", {}).get("pages", {})
    out = []

    for _, page in pages.items():
        title = page.get("title") or ""
        if not title or _is_bad_ext(title):
            continue

        infos = page.get("imageinfo") or []
        if not infos:
            continue

        ii = infos[0]
        mime = ii.get("mime") or ""

        # Skip non-images
        if not _is_good_image_mime(mime):
            continue

        meta = ii.get("extmetadata", {}) or {}
        license_short = (meta.get("LicenseShortName") or {}).get("value", "")
        usage_terms = (meta.get("UsageTerms") or {}).get("value", "")

        # Prefer thumbnail URL for stability & size
        thumburl = ii.get("thumburl") or ""
        origurl = ii.get("url") or ""
        url = thumburl or origurl

        out.append({
            "source": "wikimedia_commons",
            "title": title,
            "url": url,
            "mime": mime,
            "license": license_short or usage_terms,
            "extra": {
                "artist": (meta.get("Artist") or {}).get("value", ""),
                "credit": (meta.get("Credit") or {}).get("value", ""),
                "original_url": origurl,
                "thumb_url": thumburl,
            },
        })

    return out


async def download(item: dict, out_dir: str) -> str | None:
    """
    Download image thumbnail. If 403/other error, skip and return None.
    """
    if not settings.COMMONS_DOWNLOAD:
        return None

    url = item.get("url")
    if not url:
        return None

    os.makedirs(out_dir, exist_ok=True)
    filename = _safe_filename(item.get("title", "commons_file"))
    path = os.path.join(out_dir, filename)

    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path

    try:
        # Wikimedia prefers a commons referer sometimes
        content = await get_bytes(url, referer="https://commons.wikimedia.org/")
    except httpx.HTTPStatusError as e:
        # 403 or other: don't crash your whole pipeline
        return None
    except Exception:
        return None

    # sanity: avoid writing empty
    if not content:
        return None

    with open(path, "wb") as f:
        f.write(content)
    return path

import os
from typing import Iterable
import httpx
import logging

from .http import post_form, get_bytes
from ..config import settings

_log = logging.getLogger(__name__)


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


async def search_categories(query: str, limit: int = 10) -> list[str]:
    """
    Search for Commons categories by name (returns category titles).
    """
    payload = {
        "action": "query",
        "format": "json",
        "list": "search",
        "srsearch": f"category:{query}",
        "srlimit": str(limit),
    }
    data = await post_form(settings.COMMONS_API, payload)
    titles = [it["title"] for it in data.get("query", {}).get("search", [])]
    return titles


async def category_files(category_title: str, limit: int = 12) -> list[str]:
    """
    List file titles under a Commons category.
    """
    payload = {
        "action": "query",
        "format": "json",
        "list": "categorymembers",
        "cmtitle": category_title,
        "cmtype": "file",
        "cmlimit": str(limit),
    }
    data = await post_form(settings.COMMONS_API, payload)
    items = data.get("query", {}).get("categorymembers", []) or []
    titles = [it.get("title") for it in items if it.get("title")]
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
    title = item.get("title") or ""

    os.makedirs(out_dir, exist_ok=True)
    filename = _safe_filename(title or "commons_file")
    path = os.path.join(out_dir, filename)

    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path

    # Wikimedia sometimes blocks generic requests; retry with referer
    try:
        content = await get_bytes(url)
    except httpx.HTTPStatusError as e:
        if e.response is not None and e.response.status_code == 403:
            try:
                content = await get_bytes(url, referer="https://commons.wikimedia.org/")
                if content:
                    _log.info("commons.download retry_referer ok title=%s", title)
            except httpx.HTTPStatusError:
                content = None
            except Exception:
                content = None
        else:
            return None
    except Exception:
        return None

    # Final fallback: Special:FilePath/<filename>
    if not content and title:
        fn = title.split(":", 1)[-1]
        fallback = f"https://commons.wikimedia.org/wiki/Special:FilePath/{fn}"
        try:
            content = await get_bytes(fallback, referer="https://commons.wikimedia.org/")
            if content:
                _log.info("commons.download fallback_filepath ok title=%s", title)
        except httpx.HTTPStatusError:
            content = None
        except Exception:
            content = None

    # sanity: avoid writing empty
    if not content:
        return None

    with open(path, "wb") as f:
        f.write(content)
    return path

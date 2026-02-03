from __future__ import annotations

import re
from dataclasses import dataclass
import httpx
from bs4 import BeautifulSoup

from .http import get_text


@dataclass
class TripComAttraction:
    url: str
    title: str | None = None
    rating: float | None = None
    review_count: int | None = None
    address: str | None = None
    opening_hours: str | None = None
    ticket_info: str | None = None
    highlights: list[str] | None = None


_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)")


def _to_float(s: str | None) -> float | None:
    if not s:
        return None
    m = _NUM_RE.search(s.replace(",", ""))
    return float(m.group(1)) if m else None


def _to_int(s: str | None) -> int | None:
    if not s:
        return None
    digits = re.sub(r"[^\d]", "", s)
    return int(digits) if digits else None


def _clean(s: str | None) -> str | None:
    if not s:
        return None
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


def _pick_first_text(soup: BeautifulSoup, selectors: list[str]) -> str | None:
    for sel in selectors:
        el = soup.select_one(sel)
        if el:
            t = _clean(el.get_text(" ", strip=True))
            if t:
                return t
    return None


def _collect_list_text(soup: BeautifulSoup, selectors: list[str], limit: int = 8) -> list[str]:
    for sel in selectors:
        els = soup.select(sel)
        items = []
        for e in els[:limit]:
            t = _clean(e.get_text(" ", strip=True))
            if t:
                items.append(t)
        if items:
            return items
    return []


async def fetch_tripcom_attraction_by_url(url: str) -> dict:
    """
    Scrape a Trip.com travel-guide attraction page (HTML).
    NOTE: Trip.com changes DOM often; this uses multiple fallbacks.
    """
    # Trip.com often returns 404 for invalid/expired URLs. Don't retry via shared get_text().
    try:
        async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as c:
            r = await c.get(url, headers={"User-Agent": "MapToGoCollector/0.1"})
            if r.status_code >= 400:
                return {
                    "source": "tripcom_travel_guide",
                    "url": url,
                    "error": "http_error",
                    "status": r.status_code,
                }
            html = r.text
    except httpx.HTTPError as e:
        return {
            "source": "tripcom_travel_guide",
            "url": url,
            "error": "http_error",
            "status": None,
            "detail": str(e),
        }
    soup = BeautifulSoup(html, "lxml")

    # Title candidates
    title = _pick_first_text(soup, [
        "h1",
        "header h1",
        '[data-testid="title"]',
        ".title",
        ".attraction-title",
    ])

    # Rating candidates (Trip.com typically shows a rating like 4.6/5)
    rating_text = _pick_first_text(soup, [
        '[class*="rating"]',
        '[data-testid*="rating"]',
        ".score",
    ])
    rating = _to_float(rating_text)

    # Review count candidates
    review_text = _pick_first_text(soup, [
        '[class*="review"]',
        '[data-testid*="review"]',
        ".comment",
    ])
    review_count = _to_int(review_text)

    # Address / location candidates
    address = _pick_first_text(soup, [
        '[class*="address"]',
        '[data-testid*="address"]',
        ".location",
    ])

    # Opening hours candidates
    opening_hours = _pick_first_text(soup, [
        '[class*="open"]',
        '[data-testid*="open"]',
        ".opening-hours",
        ".openTime",
    ])

    # Ticket/price text candidates (often “From $…” or “Tickets” block)
    ticket_info = _pick_first_text(soup, [
        '[class*="ticket"]',
        '[data-testid*="ticket"]',
        '[class*="price"]',
    ])

    # Highlights / “recommended reasons”
    highlights = _collect_list_text(soup, [
        "ul li",
        '[class*="highlights"] li',
        '[data-testid*="highlights"] li',
    ], limit=8)

    # As a fallback, try pulling a short “intro/summary”
    intro = _pick_first_text(soup, [
        '[class*="summary"]',
        '[class*="intro"]',
        '[data-testid*="summary"]',
    ])

    out = {
        "source": "tripcom_travel_guide",
        "url": url,
        "title": title,
        "rating": rating,
        "review_count": review_count,
        "address": address,
        "opening_hours": opening_hours,
        "ticket_info": ticket_info,
        "highlights": highlights,
        "intro": intro,
    }

    # If the page is blocked / empty, soup might be very small.
    # Caller can check title/rating presence.
    return out

import re
import logging
import httpx

from .http import post_form
from ..config import settings
from ..utils.geo_score import score_candidate


_log = logging.getLogger(__name__)

def _escape_osm_value(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace('"', '\\"')


def _spot_query(name: str) -> str:
    exact = _escape_osm_value(name)
    regex = re.escape(name)
    return f"""
    [out:json][timeout:25];
    (
      nwr["name"="{exact}"](area:3600065627);
      nwr["name:zh"="{exact}"](area:3600065627);
      nwr["name"~"{regex}"]["tourism"](area:3600065627);
      nwr["name:zh"~"{regex}"]["tourism"](area:3600065627);
    );
    out center 60;
    """


def _overpass_urls() -> list[str]:
    raw = (settings.OVERPASS_URLS or "").strip()
    if raw:
        parts = [p.strip() for p in re.split(r"[;,]", raw) if p.strip()]
        return parts if parts else [settings.OVERPASS_URL]
    return [settings.OVERPASS_URL]


def _poi_query(lat: float, lon: float, radius: int = 1500) -> str:
    return f"""
    [out:json][timeout:25];
    (
      nwr(around:{radius},{lat},{lon})["amenity"="restaurant"];
      nwr(around:{radius},{lat},{lon})["tourism"="hotel"];
      nwr(around:{radius},{lat},{lon})["amenity"="toilets"];
      nwr(around:{radius},{lat},{lon})["tourism"="viewpoint"];
      nwr(around:{radius},{lat},{lon})["tourism"="information"];
      nwr(around:{radius},{lat},{lon})["tourism"="attraction"];
      nwr(around:{radius},{lat},{lon})["amenity"="parking"];
      nwr(around:{radius},{lat},{lon})["amenity"="bicycle_parking"];
      nwr(around:{radius},{lat},{lon})["highway"="bus_stop"];
      nwr(around:{radius},{lat},{lon})["public_transport"="station"];
      nwr(around:{radius},{lat},{lon})["public_transport"="stop_position"];
      nwr(around:{radius},{lat},{lon})["railway"="station"];
      nwr(around:{radius},{lat},{lon})["railway"="subway_entrance"];
      nwr(around:{radius},{lat},{lon})["entrance"];
    );
    out center 300;
    """


def _center(e):
    if "lat" in e and "lon" in e:
        return e["lat"], e["lon"]
    c = e.get("center")
    if c and "lat" in c and "lon" in c:
        return c["lat"], c["lon"]
    return None


async def geocode_best(name: str, province: str | None = None) -> dict | None:
    last_err: Exception | None = None
    data = None
    for url in _overpass_urls():
        try:
            data = await post_form(url, {"data": _spot_query(name)})
            break
        except Exception as exc:
            last_err = exc
            if isinstance(exc, httpx.HTTPStatusError) and 400 <= exc.response.status_code < 500:
                break
            _log.warning("overpass.geocode_best failed on %s: %s", url, exc)
            continue
    if data is None:
        if settings.OVERPASS_SKIP_ERRORS:
            _log.warning("overpass.geocode_best skipped for %s (all endpoints failed)", name)
            return None
        if last_err:
            raise last_err
        return None
    elems = data.get("elements", [])
    candidates = []

    for e in elems:
        c = _center(e)
        if not c:
            continue
        tags = e.get("tags", {})
        s = score_candidate(name, province, tags)
        candidates.append((s, e, c, tags))

    if not candidates:
        return None

    candidates.sort(key=lambda x: x[0], reverse=True)
    best_score, best_e, (lat, lon), tags = candidates[0]

    return {
        "lat": lat,
        "lon": lon,
        "confidence": float(best_score),
        "source": "osm_overpass_scored",
        "osm": {"type": best_e.get("type"), "id": best_e.get("id"), "tags": tags},
        "alternatives": [
            {
                "confidence": float(s),
                "lat": _center(e)[0] if _center(e) else None,
                "lon": _center(e)[1] if _center(e) else None,
                "osm_type": e.get("type"),
                "osm_id": e.get("id"),
                "name": (t.get("name:zh") or t.get("name") or "")
            }
            for (s, e, _, t) in candidates[1:6]
        ]
    }


async def nearby_pois(lat: float, lon: float, radius: int = 1500) -> list[dict]:
    last_err: Exception | None = None
    data = None
    for url in _overpass_urls():
        try:
            data = await post_form(url, {"data": _poi_query(lat, lon, radius)})
            break
        except Exception as exc:
            last_err = exc
            if isinstance(exc, httpx.HTTPStatusError) and 400 <= exc.response.status_code < 500:
                break
            _log.warning("overpass.nearby_pois failed on %s: %s", url, exc)
            continue
    if data is None:
        if settings.OVERPASS_SKIP_ERRORS:
            _log.warning("overpass.nearby_pois skipped for lat=%s lon=%s (all endpoints failed)", lat, lon)
            return []
        if last_err:
            raise last_err
        return []
    out = []
    for e in data.get("elements", []):
        c = e.get("center") or {}
        elat = e.get("lat", c.get("lat"))
        elon = e.get("lon", c.get("lon"))
        if elat is None or elon is None:
            continue
        tags = e.get("tags", {})
        out.append({
            "name": tags.get("name") or tags.get("name:zh") or "Unnamed",
            "type": tags.get("amenity") or tags.get("tourism") or "poi",
            "lat": elat,
            "lon": elon,
            "tags": tags,
        })
    return out

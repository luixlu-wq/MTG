from __future__ import annotations

from .geo_math import haversine_m


_ATTRACTION_TYPES = {
    "attraction",
    "viewpoint",
    "information",
    "museum",
    "theme_park",
}
_LOGISTICS_TYPES = {
    "parking",
    "bicycle_parking",
    "bus_stop",
    "station",
    "stop_position",
    "railway_station",
    "subway_entrance",
    "toilets",
}


def _dedupe_by_name(items: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for item in items:
        name = (item.get("name") or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(item)
    return out


def _sort_by_distance(items: list[dict], lat: float, lon: float) -> list[dict]:
    def _dist(x):
        return haversine_m(lat, lon, x.get("lat"), x.get("lon"))
    return sorted(items, key=_dist)


def _nearest_neighbor_order(items: list[dict], start_lat: float, start_lon: float) -> list[dict]:
    if not items:
        return []
    remaining = items[:]
    order = []
    cur_lat, cur_lon = start_lat, start_lon
    while remaining:
        remaining.sort(key=lambda x: haversine_m(cur_lat, cur_lon, x.get("lat"), x.get("lon")))
        nxt = remaining.pop(0)
        order.append(nxt)
        cur_lat, cur_lon = nxt.get("lat"), nxt.get("lon")
    return order


def _route_distance_m(points: list[dict], start_lat: float, start_lon: float) -> float:
    if not points:
        return 0.0
    total = 0.0
    cur_lat, cur_lon = start_lat, start_lon
    for p in points:
        total += haversine_m(cur_lat, cur_lon, p.get("lat"), p.get("lon"))
        cur_lat, cur_lon = p.get("lat"), p.get("lon")
    return total


def build_travel_details(spot: dict) -> dict:
    geo = spot.get("geo") or {}
    lat = geo.get("lat")
    lon = geo.get("lon")
    if lat is None or lon is None:
        return {}

    pois = spot.get("pois") or []
    candidates = [
        p for p in pois
        if p.get("lat") is not None
        and p.get("lon") is not None
        and (p.get("type") in _ATTRACTION_TYPES)
    ]

    logistics = [
        p for p in pois
        if p.get("lat") is not None
        and p.get("lon") is not None
        and (p.get("type") in _LOGISTICS_TYPES)
    ]

    candidates = _dedupe_by_name(candidates)
    candidates = _sort_by_distance(candidates, lat, lon)

    attractions = [
        {
            "name": p.get("name"),
            "type": p.get("type"),
            "lat": p.get("lat"),
            "lon": p.get("lon"),
        }
        for p in candidates[:10]
    ]

    routes = []
    if candidates:
        ordered = _nearest_neighbor_order(candidates, lat, lon)
        short = ordered[:3]
        classic = ordered[:6]

        if short:
            short_dist = _route_distance_m(short, lat, lon)
            routes.append({
                "name": "short",
                "duration_minutes": 120,
                "waypoints": [
                    {"name": p.get("name"), "type": p.get("type"), "lat": p.get("lat"), "lon": p.get("lon")}
                    for p in short
                ],
                "quality": {
                    "waypoint_count": len(short),
                    "distance_m": int(short_dist),
                },
                "notes": ["紧凑路线，适合2小时内打卡", "尽量少走回头路"],
            })
        if len(classic) >= 4:
            classic_dist = _route_distance_m(classic, lat, lon)
            routes.append({
                "name": "classic",
                "duration_minutes": 240,
                "waypoints": [
                    {"name": p.get("name"), "type": p.get("type"), "lat": p.get("lat"), "lon": p.get("lon")}
                    for p in classic
                ],
                "quality": {
                    "waypoint_count": len(classic),
                    "distance_m": int(classic_dist),
                },
                "notes": ["经典路线，适合半天游", "可在观景点适当停留拍照"],
            })

    out = {
        "location": {"lat": lat, "lon": lon},
    }
    if attractions:
        out["attractions"] = attractions
    if logistics:
        logistics = _sort_by_distance(logistics, lat, lon)[:8]
        out["logistics"] = [
            {"name": p.get("name"), "type": p.get("type"), "lat": p.get("lat"), "lon": p.get("lon")}
            for p in logistics
        ]
    if routes:
        out["routes"] = routes
    return out

import re


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", (s or "")).lower()


def score_candidate(spot_name: str, province: str | None, tags: dict) -> float:
    name = tags.get("name:zh") or tags.get("name") or ""
    tourism = tags.get("tourism", "")
    place = tags.get("place", "")
    boundary = tags.get("boundary", "")

    sn = _norm(spot_name)
    n = _norm(name)

    score = 0.20

    if n == sn and n:
        score += 0.45
    elif sn and n and (sn in n or n in sn):
        score += 0.25
    else:
        score -= 0.05

    if tourism in {"attraction", "viewpoint", "museum", "theme_park", "zoo"}:
        score += 0.15
    elif tourism:
        score += 0.08

    if boundary == "administrative" or place in {"city", "town", "village"}:
        score -= 0.15

    prov = _norm(province or "")
    if prov:
        hint_fields = [
            tags.get("addr:province", ""),
            tags.get("is_in:province", ""),
            tags.get("is_in", ""),
            tags.get("addr:region", ""),
        ]
        if any(prov and prov in _norm(x) for x in hint_fields if x):
            score += 0.10

    if score < 0.0:
        score = 0.0
    if score > 1.0:
        score = 1.0
    return score

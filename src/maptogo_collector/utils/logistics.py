def _pick(pois: list[dict], types: set[str], k: int = 5) -> list[str]:
    out = []
    for p in pois:
        if p.get("type") in types and p.get("name") and p.get("name") not in out:
            out.append(p.get("name"))
        if len(out) >= k:
            break
    return out


def derive_logistics_from_pois(pois: list[dict]) -> list[str]:
    if not pois:
        return []

    bus = _pick(pois, {"bus_stop", "bus_station", "public_transport_stop"}, k=4)
    rail = _pick(pois, {"railway_station", "subway_entrance", "station"}, k=4)
    parking = _pick(pois, {"parking", "bicycle_parking"}, k=4)
    entrance = _pick(pois, {"entrance"}, k=4)
    info = _pick(pois, {"information"}, k=3)

    lines = []
    if entrance:
        lines.append("入口/出入口：" + "、".join(entrance))
    if bus:
        lines.append("公交/站点：" + "、".join(bus))
    if rail:
        lines.append("轨道/车站：" + "、".join(rail))
    if parking:
        lines.append("停车：" + "、".join(parking))
    if info:
        lines.append("游客中心/咨询：" + "、".join(info))
    return lines

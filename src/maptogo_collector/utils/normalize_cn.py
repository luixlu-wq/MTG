import re

SPECIAL = {
    "北京市": "北京",
    "天津市": "天津",
    "上海市": "上海",
    "重庆市": "重庆",
    "内蒙古自治区": "内蒙古",
    "广西壮族自治区": "广西",
    "宁夏回族自治区": "宁夏",
    "新疆维吾尔自治区": "新疆",
    "西藏自治区": "西藏",
    "香港特别行政区": "香港",
    "澳门特别行政区": "澳门",
}

_SUFFIXES = ["特别行政区", "维吾尔自治区", "壮族自治区", "回族自治区", "自治区", "省", "市"]


def normalize_province(prov: str | None) -> str | None:
    if not prov:
        return None
    prov = prov.strip()
    if prov in SPECIAL:
        return SPECIAL[prov]
    for suf in _SUFFIXES:
        if prov.endswith(suf):
            prov = prov[: -len(suf)]
            break
    prov = re.sub(r"\s+", "", prov)
    return prov or None

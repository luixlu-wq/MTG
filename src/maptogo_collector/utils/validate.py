import re
from typing import Tuple


_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_YEAR_ONLY_RE = re.compile(r"^(?:19|20)\d{2}年?$")
_BAD_NAME_HINTS = [
    "评定年度", "评定名单", "名单", "公告", "通知", "附件", "来源", "链接",
    "文化和旅游部", "文化和旅游", "文旅部", "国家", "试点", "监督", "示范",
    "指标", "考核", "结果", "序号", "年份"
]


def is_plausible_spot_name(name: str) -> bool:
    if not name:
        return False
    name = name.strip(" \t-—·•")
    if len(name) < 2 or len(name) > 60:
        return False
    if not _CJK_RE.search(name):
        return False
    if _YEAR_ONLY_RE.fullmatch(name):
        return False
    if any(h in name for h in _BAD_NAME_HINTS):
        return False
    return True


def validate_spot_record(spot: dict) -> Tuple[dict, list[str]]:
    errors: list[str] = []

    name = (spot.get("name") or "").strip()
    if not name:
        errors.append("missing_name")
    elif not is_plausible_spot_name(name):
        errors.append("implausible_name")

    grade = (spot.get("grade") or "").strip().upper()
    if grade and grade != "5A":
        errors.append("unexpected_grade")

    year = spot.get("listed_year")
    if year is not None:
        try:
            year_int = int(year)
            if year_int < 1980 or year_int > 2100:
                errors.append("listed_year_out_of_range")
            spot["listed_year"] = year_int
        except (TypeError, ValueError):
            errors.append("listed_year_invalid")

    geo = spot.get("geo") or {}
    if geo:
        lat = geo.get("lat")
        lon = geo.get("lon")
        if lat is None or lon is None:
            errors.append("geo_missing_latlon")
        else:
            try:
                lat = float(lat)
                lon = float(lon)
                if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                    errors.append("geo_out_of_range")
                geo["lat"] = lat
                geo["lon"] = lon
            except (TypeError, ValueError):
                errors.append("geo_invalid")
        spot["geo"] = geo

    text_zh = spot.get("text_zh")
    if text_zh is None:
        spot["text_zh"] = {}
    elif not isinstance(text_zh, dict):
        errors.append("text_zh_not_dict")
        spot["text_zh"] = {}

    pois = spot.get("pois")
    if pois is None:
        spot["pois"] = []
    elif not isinstance(pois, list):
        errors.append("pois_not_list")
        spot["pois"] = []

    media = spot.get("media")
    if media is None:
        spot["media"] = []
    elif not isinstance(media, list):
        errors.append("media_not_list")
        spot["media"] = []

    return spot, errors

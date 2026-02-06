from __future__ import annotations

import re
import logging
from dataclasses import dataclass
from bs4 import BeautifulSoup

from .http import get_text
from ..config import settings


@dataclass
class MctSpot:
    name: str
    province: str | None
    year: int | None
    source_url: str


_CN_PROVINCES = [
    "北京市","天津市","河北省","山西省","内蒙古自治区","辽宁省","吉林省","黑龙江省","上海市","江苏省","浙江省",
    "安徽省","福建省","江西省","山东省","河南省","湖北省","湖南省","广东省","广西壮族自治区","海南省","重庆市",
    "四川省","贵州省","云南省","西藏自治区","陕西省","甘肃省","青海省","宁夏回族自治区","新疆维吾尔自治区",
    "香港特别行政区","澳门特别行政区","台湾省"
]

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_YEAR_ONLY_RE = re.compile(r"^(?:19|20)\d{2}年?$")
_BAD_NAME_HINTS = [
    "评定年度", "评定名单", "名单", "公告", "通知", "附件", "来源", "链接",
    "文化和旅游部", "文化和旅游", "文旅部", "国家", "试点", "监督", "示范",
    "指标", "考核", "结果", "序号", "年份"
]

_log = logging.getLogger(__name__)

# Match patterns like:
# 八达岭—慕田峪长城旅游区, 北京市, 2007年
# 衡水市衡水湖旅游景区 2024年
_RE_ITEM = re.compile(
    r"""
    (?P<name>[^,;，；\n]{2,80}?)        # name
    (?:[,，]\s*(?P<prov>[^,;，；\n]{2,20}))?   # optional province
    (?:[,，]|\s)+
    (?P<year>(?:19|20)\d{2})\s*年
    """,
    re.VERBOSE
)

# Sometimes the fallback endpoint groups by province, then lists items like:
# 河北  衡水市衡水湖旅游景区2024年
_RE_INLINE = re.compile(r"(?P<name>[^0-9]{2,80}?)(?P<year>(?:19|20)\d{2})年")


def _is_plausible_name(name: str) -> bool:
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


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\r\n|\r", "\n", text)
    return text


def _parse_from_text(text: str, source_url: str) -> list[MctSpot]:
    text = _normalize_whitespace(text)
    hits: list[MctSpot] = []
    total_matches = 0

    # Normalize Chinese punctuation to improve regex matches
    text2 = text.replace("；", ";").replace("，", ",")
    for m in _RE_ITEM.finditer(text2):
        total_matches += 1
        name = m.group("name").strip()
        prov = (m.group("prov") or "").strip() or None
        year = int(m.group("year"))

        # Filter obvious non-spot text
        if not _is_plausible_name(name):
            continue
        if prov and prov not in _CN_PROVINCES:
            prov = None

        hits.append(MctSpot(name=name, province=prov, year=year, source_url=source_url))

    # If province missing, we can try to infer from nearby tokens (best-effort)
    # Not required; normalization happens later anyway.
    _log.info("mct.parse_text source=%s matches=%s accepted=%s", source_url, total_matches, len(hits))
    return hits


def _dedupe(spots: list[MctSpot]) -> list[MctSpot]:
    seen = {}
    for s in spots:
        key = (s.name, s.province, s.year)
        seen[key] = s
    return list(seen.values())


async def fetch_mct_5a_list() -> list[MctSpot]:
    # Primary: official query page (has a big text block listing spots)
    primary_url = settings.MCT_5A_URL
    html = await get_text(primary_url)
    _log.info("mct.fetch primary_url=%s html_bytes=%s", primary_url, len(html.encode("utf-8")))
    soup = BeautifulSoup(html, "lxml")

    # Get visible text and parse
    page_text = soup.get_text("\n")
    spots = _parse_from_text(page_text, source_url=primary_url)
    _log.info("mct.fetch primary_parsed=%s", len(spots))

    # Fallback: data service page that also lists 5A attractions
    if len(spots) < 50:
        fallback_url = "https://sjfw.mct.gov.cn/site/dataservice/rural?type=10"
        try:
            html2 = await get_text(fallback_url)
            _log.info("mct.fetch fallback_url=%s html_bytes=%s", fallback_url, len(html2.encode("utf-8")))
            soup2 = BeautifulSoup(html2, "lxml")
            txt2 = soup2.get_text("\n")
            # This page sometimes lists province headings + inline entries
            # We parse lines and capture year suffix.
            cur_prov = None
            out2: list[MctSpot] = []
            for ln in [x.strip() for x in txt2.splitlines() if x.strip()]:
                if ln in _CN_PROVINCES:
                    cur_prov = ln
                    continue
                m = _RE_INLINE.search(ln)
                if m:
                    name = m.group("name").strip()
                    if not _is_plausible_name(name):
                        continue
                    year = int(m.group("year"))
                    out2.append(MctSpot(name=name, province=cur_prov, year=year, source_url=fallback_url))
            spots.extend(out2)
            _log.info("mct.fetch fallback_parsed=%s", len(out2))
        except Exception:
            pass

    spots = _dedupe(spots)

    # If still empty, surface the error clearly instead of silent success
    if not spots:
        raise RuntimeError(
            "fetch_mct_5a_list(): parsed 0 spots from MCT sources. "
            "The website layout may have changed, or the HTML content isn't accessible."
        )

    return spots

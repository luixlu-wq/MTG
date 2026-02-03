import re
from .http import get_json

WIKI_API = "https://zh.wikipedia.org/w/api.php"


async def fetch_page_extract(title: str) -> dict | None:
    params = {
        "action": "query",
        "format": "json",
        "prop": "extracts",
        "explaintext": "1",
        "titles": title,
        "redirects": "1"
    }
    data = await get_json(WIKI_API, params=params)
    pages = data.get("query", {}).get("pages", {})
    for _, p in pages.items():
        if "missing" in p:
            return None
        extract = p.get("extract") or ""
        return {"title": p.get("title"), "extract": extract}
    return None


def summarize_extract(extract: str, max_chars: int = 2000) -> dict:
    extract = re.sub(r"\n{3,}", "\n\n", (extract or "")).strip()
    short_intro = (extract.split("\n\n")[0] if extract else "")[:400]
    highlights = []
    for para in extract.split("\n\n")[1:8]:
        t = para.strip()
        if 40 <= len(t) <= 220:
            highlights.append(t)
        if len(highlights) >= 6:
            break
    return {
        "short_intro": short_intro,
        "highlights": highlights,
        "full_extract": extract[:max_chars]
    }


def _extract_sections(extract: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    if not extract:
        return sections
    # Split on headings like "== 历史 =="
    parts = re.split(r"\n==\s*(.+?)\s*==\n", extract)
    if not parts:
        return sections
    # parts[0] is intro; then pairs of (title, content)
    for i in range(1, len(parts) - 1, 2):
        title = parts[i].strip()
        content = parts[i + 1].strip()
        if not title or not content:
            continue
        paras = [p.strip() for p in content.split("\n\n") if p.strip()]
        sections[title] = paras
    return sections


def extract_details_from_extract(extract: str) -> dict:
    sections = _extract_sections(extract)
    details: dict[str, list[str]] = {"history": [], "culture": [], "logistics": [], "mythology": []}

    title_map = {
        "history": ["历史", "沿革", "发展", "形成", "变迁", "沿革与发展"],
        "culture": ["文化", "人文", "民俗", "传统", "艺术", "宗教", "建筑"],
        "logistics": ["交通", "游览", "门票", "开放时间", "交通方式", "游览信息", "参观", "游玩", "到达方式"],
        "mythology": ["神话", "传说", "故事", "legend", "傳說", "神話"],
    }

    for key, titles in title_map.items():
        for t in titles:
            for sec_title, paras in sections.items():
                if t in sec_title:
                    details[key].extend(paras[:3])

    # Fallback: keyword scan in paragraphs if section not found
    if extract:
        paras = [p.strip() for p in extract.split("\n\n") if p.strip()]
        kw = {
            "history": ["历史", "沿革", "始建", "创建", "建于"],
            "culture": ["文化", "人文", "民俗", "宗教", "传统", "艺术"],
            "logistics": ["交通", "门票", "开放时间", "路线", "参观", "游览"],
            "mythology": ["神话", "传说", "故事"],
        }
        for key, kws in kw.items():
            if details[key]:
                continue
            for p in paras:
                if any(k in p for k in kws):
                    details[key].append(p)
                if len(details[key]) >= 3:
                    break

    return {k: v for k, v in details.items() if v}


async def enrich_with_wikipedia_zh(spot_name: str) -> dict:
    page = await fetch_page_extract(spot_name)
    if not page:
        return {}
    details = extract_details_from_extract(page["extract"])
    return {
        "wiki_title": page["title"],
        **summarize_extract(page["extract"]),
        "details": details,
    }

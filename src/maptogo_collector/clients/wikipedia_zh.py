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


async def enrich_with_wikipedia_zh(spot_name: str) -> dict:
    page = await fetch_page_extract(spot_name)
    if not page:
        return {}
    return {
        "wiki_title": page["title"],
        **summarize_extract(page["extract"])
    }

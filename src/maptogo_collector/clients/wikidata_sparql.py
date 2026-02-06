from __future__ import annotations

import logging
import re
import random
import asyncio

from .http import get_json
from ..config import settings

_log = logging.getLogger(__name__)


def _sparql_urls() -> list[str]:
    raw = (settings.WIKIDATA_SPARQL_URLS or "").strip()
    if raw:
        parts = [p.strip() for p in re.split(r"[;,]", raw) if p.strip()]
        return parts if parts else [settings.WIKIDATA_SPARQL_URL]
    return [settings.WIKIDATA_SPARQL_URL]


def _build_label_query(label_zh: str) -> str:
    if settings.WIKIDATA_SPARQL_LOOSE:
        return f"""
        SELECT ?item ?itemLabel
               (SAMPLE(?coord) AS ?coord)
               (SAMPLE(?officialWebsite) AS ?officialWebsite)
               (GROUP_CONCAT(DISTINCT ?heritageLabel; separator="|") AS ?heritageLabels)
               (GROUP_CONCAT(DISTINCT ?adminLabel; separator="|") AS ?adminLabels)
               (GROUP_CONCAT(DISTINCT ?partOfLabel; separator="|") AS ?partOfLabels)
               (GROUP_CONCAT(DISTINCT ?countryLabel; separator="|") AS ?countryLabels)
               (GROUP_CONCAT(DISTINCT ?inception; separator="|") AS ?inception)
               (SAMPLE(?articleZh) AS ?articleZh)
               (SAMPLE(?articleEn) AS ?articleEn)
        WHERE {{
          ?item rdfs:label ?label .
          FILTER(lang(?label) = "zh")
          FILTER(CONTAINS(LCASE(STR(?label)), LCASE("{label_zh}")))
          OPTIONAL {{ ?item wdt:P625 ?coord . }}
          OPTIONAL {{ ?item wdt:P856 ?officialWebsite . }}
          OPTIONAL {{ ?item wdt:P1435 ?heritage . }}
          OPTIONAL {{ ?item wdt:P131 ?admin . }}
          OPTIONAL {{ ?item wdt:P361 ?partOf . }}
          OPTIONAL {{ ?item wdt:P17 ?country . }}
          OPTIONAL {{ ?item wdt:P571 ?inception . }}
          OPTIONAL {{
            ?articleZh schema:about ?item ;
              schema:isPartOf <https://zh.wikipedia.org/> ;
              schema:name ?articleZh .
          }}
          OPTIONAL {{
            ?articleEn schema:about ?item ;
              schema:isPartOf <https://en.wikipedia.org/> ;
              schema:name ?articleEn .
          }}
          SERVICE wikibase:label {{ bd:serviceParam wikibase:language "zh,en". }}
        }}
        GROUP BY ?item ?itemLabel
        LIMIT 1
        """
    return f"""
    SELECT ?item ?itemLabel
           (SAMPLE(?coord) AS ?coord)
           (SAMPLE(?officialWebsite) AS ?officialWebsite)
           (GROUP_CONCAT(DISTINCT ?heritageLabel; separator="|") AS ?heritageLabels)
           (GROUP_CONCAT(DISTINCT ?adminLabel; separator="|") AS ?adminLabels)
           (GROUP_CONCAT(DISTINCT ?partOfLabel; separator="|") AS ?partOfLabels)
           (GROUP_CONCAT(DISTINCT ?countryLabel; separator="|") AS ?countryLabels)
           (GROUP_CONCAT(DISTINCT ?inception; separator="|") AS ?inception)
           (SAMPLE(?articleZh) AS ?articleZh)
           (SAMPLE(?articleEn) AS ?articleEn)
    WHERE {{
      ?item rdfs:label "{label_zh}"@zh .
      OPTIONAL {{ ?item wdt:P625 ?coord . }}
      OPTIONAL {{ ?item wdt:P856 ?officialWebsite . }}
      OPTIONAL {{ ?item wdt:P1435 ?heritage . }}
      OPTIONAL {{ ?item wdt:P131 ?admin . }}
      OPTIONAL {{ ?item wdt:P361 ?partOf . }}
      OPTIONAL {{ ?item wdt:P17 ?country . }}
      OPTIONAL {{ ?item wdt:P571 ?inception . }}
      OPTIONAL {{
        ?articleZh schema:about ?item ;
          schema:isPartOf <https://zh.wikipedia.org/> ;
          schema:name ?articleZh .
      }}
      OPTIONAL {{
        ?articleEn schema:about ?item ;
          schema:isPartOf <https://en.wikipedia.org/> ;
          schema:name ?articleEn .
      }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "zh,en". }}
    }}
    GROUP BY ?item ?itemLabel
    LIMIT 1
    """


async def query_by_label_zh(label_zh: str) -> dict:
    if not settings.WIKIDATA_SPARQL_ENABLED:
        _log.info("wikidata.sparql disabled; skipping label=%s", label_zh)
        return {}
    query = _build_label_query(label_zh)
    params = {"format": "json", "query": query}
    last_err: Exception | None = None
    for url in _sparql_urls():
        try:
            data = await get_json(url, params=params)
            return data
        except Exception as exc:
            last_err = exc
            _log.warning("wikidata.sparql failed on %s: %s", url, exc)
            await asyncio.sleep(random.uniform(2.0, 5.0))
            continue
    if last_err:
        raise last_err
    return {}

from __future__ import annotations

from .http import get_json
from ..config import settings


def _build_label_query(label_zh: str) -> str:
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
    query = _build_label_query(label_zh)
    params = {"format": "json", "query": query}
    data = await get_json(settings.WIKIDATA_SPARQL_URL, params=params)
    return data

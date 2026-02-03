import os
import json
import math
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from ..utils.geo_tile import tile_key, neighbor_tiles


def _spot_to_doc(spot: dict) -> tuple[str, dict]:
    name = spot.get("name", "")
    province = spot.get("province", "")
    text = spot.get("text_zh") or {}
    intro = text.get("short_intro", "")
    highlights = text.get("highlights") or []
    pois = spot.get("pois") or []
    geo = spot.get("geo") or {}

    poi_names = [p.get("name") for p in pois[:30] if p.get("name")]
    doc = (
        f"景区：{province}{name}\n"
        f"简介：{intro}\n"
        f"亮点：\n" + "\n".join(f"- {h}" for h in highlights[:8]) + "\n"
        f"周边POI（部分）：{', '.join(poi_names[:20])}"
    ).strip()

    lat = geo.get("lat")
    lon = geo.get("lon")

    meta = {
        "spot_id": spot.get("id"),
        "name": name,
        "province": province,
        "lat": lat,
        "lon": lon,
        "geo_conf": geo.get("confidence"),
        "grade": spot.get("grade", "5A"),
        "tile": tile_key(float(lat), float(lon), precision=10) if lat is not None and lon is not None else None
    }
    return doc, meta


def build_chroma(spots_jsonl: str, out_dir: str, collection_name: str = "maptogo_5a"):
    os.makedirs(out_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=out_dir)
    embed = SentenceTransformerEmbeddingFunction(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

    try:
        client.delete_collection(collection_name)
    except Exception:
        pass
    col = client.get_or_create_collection(collection_name, embedding_function=embed)

    ids, docs, metas = [], [], []
    with open(spots_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            spot = json.loads(line)
            sid = spot.get("id")
            if not sid:
                continue
            doc, meta = _spot_to_doc(spot)
            ids.append(sid)
            docs.append(doc)
            metas.append(meta)

            if len(ids) >= 128:
                col.add(ids=ids, documents=docs, metadatas=metas)
                ids, docs, metas = [], [], []

    if ids:
        col.add(ids=ids, documents=docs, metadatas=metas)

    return {"collection": collection_name, "persist_dir": out_dir}


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    if None in (lat1, lon1, lat2, lon2):
        return float("inf")
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def query_with_geo(chroma_dir: str, query: str, user_lat: float, user_lon: float,
                   k: int = 8, max_dist_m: int = 50000, collection_name: str = "maptogo_5a"):
    client = chromadb.PersistentClient(path=chroma_dir)
    embed = SentenceTransformerEmbeddingFunction(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    col = client.get_or_create_collection(collection_name, embedding_function=embed)

    tiles = neighbor_tiles(user_lat, user_lon, precision=10, radius=2)  # 5x5 tiles
    where = {"tile": {"$in": tiles}}

    res = col.query(query_texts=[query], n_results=max(k * 4, 30), where=where)

    hits = []
    for i in range(len(res["ids"][0])):
        sid = res["ids"][0][i]
        doc = res["documents"][0][i]
        meta = res["metadatas"][0][i]
        d = haversine_m(user_lat, user_lon, meta.get("lat"), meta.get("lon"))
        if d <= max_dist_m:
            hits.append({"id": sid, "distance_m": d, "meta": meta, "doc": doc})

    hits.sort(key=lambda x: x["distance_m"])
    return hits[:k]

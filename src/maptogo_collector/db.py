import os
import sqlite3
import json
from .config import settings


def db_path():
    return os.path.join(settings.DATA_DIR, "maptogo.sqlite")


def connect():
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    con = sqlite3.connect(db_path())
    con.execute("PRAGMA journal_mode=WAL;")
    return con


def _columns(con: sqlite3.Connection, table: str) -> set[str]:
    cur = con.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cur.fetchall()}


def _ensure_column(con: sqlite3.Connection, table: str, col: str, ddl: str):
    cols = _columns(con, table)
    if col not in cols:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def init_db():
    con = connect()

    # Base table (original)
    con.execute("""
    CREATE TABLE IF NOT EXISTS spots (
      id TEXT PRIMARY KEY,
      name TEXT NOT NULL,
      province TEXT,
      grade TEXT,
      listed_year INTEGER,

      lat REAL,
      lon REAL,
      geo_conf REAL,
      geo_source TEXT,

      fingerprint TEXT,
      updated_at TEXT,

      text_zh_json TEXT,
      pois_json TEXT,
      sources_json TEXT
    )
    """)

    con.execute("""
    CREATE TABLE IF NOT EXISTS media (
      spot_id TEXT,
      source TEXT,
      title TEXT,
      url TEXT,
      license TEXT,
      local_path TEXT,
      mime TEXT,
      extra_json TEXT,
      PRIMARY KEY (spot_id, source, title)
    )
    """)

    # 🔥 MIGRATIONS (SAFE TO RUN EVERY TIME)
    _ensure_column(con, "spots", "content_fingerprint", "TEXT")

    con.commit()
    con.close()


def get_spot_content_fingerprint(spot_id: str) -> str | None:
    # 🚨 SAFETY: ensure schema BEFORE querying
    init_db()

    con = connect()
    cur = con.execute(
        "SELECT content_fingerprint FROM spots WHERE id = ?",
        (spot_id,)
    )
    row = cur.fetchone()
    con.close()
    return row[0] if row and row[0] else None


def get_spot_fingerprint(spot_id: str) -> str | None:
    init_db()
    con = connect()
    cur = con.execute(
        "SELECT fingerprint FROM spots WHERE id = ?",
        (spot_id,)
    )
    row = cur.fetchone()
    con.close()
    return row[0] if row and row[0] else None


def existing_media_local_paths(spot_id: str) -> set[str]:
    init_db()
    con = connect()
    cur = con.execute(
        "SELECT local_path FROM media WHERE spot_id = ? AND local_path IS NOT NULL",
        (spot_id,)
    )
    rows = cur.fetchall()
    con.close()
    return {r[0] for r in rows if r and r[0]}


def upsert_spot(spot: dict):
    init_db()
    con = connect()
    con.execute("""
      INSERT INTO spots(
        id,name,province,grade,listed_year,
        lat,lon,geo_conf,geo_source,
        fingerprint,content_fingerprint,updated_at,
        text_zh_json, pois_json, sources_json
      )
      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
      ON CONFLICT(id) DO UPDATE SET
        name=excluded.name,
        province=excluded.province,
        grade=excluded.grade,
        listed_year=excluded.listed_year,
        lat=excluded.lat,
        lon=excluded.lon,
        geo_conf=excluded.geo_conf,
        geo_source=excluded.geo_source,
        fingerprint=excluded.fingerprint,
        content_fingerprint=excluded.content_fingerprint,
        updated_at=excluded.updated_at,
        text_zh_json=excluded.text_zh_json,
        pois_json=excluded.pois_json,
        sources_json=excluded.sources_json
    """, (
        spot["id"],
        spot["name"],
        spot.get("province"),
        spot.get("grade", "5A"),
        spot.get("listed_year"),
        (spot.get("geo") or {}).get("lat"),
        (spot.get("geo") or {}).get("lon"),
        (spot.get("geo") or {}).get("confidence"),
        (spot.get("geo") or {}).get("source"),
        spot.get("fingerprint"),
        spot.get("content_fingerprint"),
        spot.get("updated_at"),
        json.dumps(spot.get("text_zh") or {}, ensure_ascii=False),
        json.dumps(spot.get("pois") or [], ensure_ascii=False),
        json.dumps(spot.get("sources") or {}, ensure_ascii=False),
    ))
    con.commit()
    con.close()


def upsert_media(spot_id: str, items: list[dict]):
    init_db()
    con = connect()
    for it in items:
        con.execute("""
          INSERT INTO media(
            spot_id,source,title,url,license,local_path,mime,extra_json
          )
          VALUES(?,?,?,?,?,?,?,?)
          ON CONFLICT(spot_id,source,title) DO UPDATE SET
            url=excluded.url,
            license=excluded.license,
            local_path=excluded.local_path,
            mime=excluded.mime,
            extra_json=excluded.extra_json
        """, (
            spot_id,
            it.get("source"),
            it.get("title"),
            it.get("url"),
            it.get("license"),
            it.get("local_path"),
            it.get("mime"),
            json.dumps(it.get("extra") or {}, ensure_ascii=False)
        ))
    con.commit()
    con.close()

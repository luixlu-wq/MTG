import json
import os

from ..utils.gov_sources import is_allowed_gov_url


def validate_gov_sources(path: str, out_path: str) -> dict:
    if not os.path.exists(path):
        return {"total": 0, "bad": 0, "out": out_path, "error": "missing_gov_sources"}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f) or {}
    total = 0
    bad = 0
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)
    with open(out_path, "a", encoding="utf-8") as f:
        for spot, payload in data.items():
            urls = (payload or {}).get("urls") or []
            for u in urls:
                total += 1
                ok = is_allowed_gov_url(u)
                if not ok:
                    bad += 1
                row = {"spot": spot, "url": u, "ok": ok}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"total": total, "bad": bad, "out": out_path}

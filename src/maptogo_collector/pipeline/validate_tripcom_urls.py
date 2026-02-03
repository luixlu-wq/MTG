import json
import os

import httpx


async def validate_tripcom_urls(
    url_map_path: str,
    out_path: str,
    timeout_sec: float = 20.0,
    clean_bad: bool = False,
) -> dict:
    if not os.path.exists(url_map_path):
        return {"total": 0, "ok": 0, "bad": 0, "out": out_path, "error": "missing_url_map"}

    with open(url_map_path, "r", encoding="utf-8") as f:
        url_map = json.load(f) or {}

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    total = 0
    ok = 0
    bad = 0

    async with httpx.AsyncClient(timeout=timeout_sec, follow_redirects=True) as c:
        for name, url in url_map.items():
            if not url:
                continue
            total += 1
            status = None
            final_url = None
            error = None
            try:
                r = await c.get(url, headers={"User-Agent": "MapToGoCollector/0.1"})
                status = r.status_code
                final_url = str(r.url)
                if status == 200:
                    ok += 1
                else:
                    bad += 1
            except Exception as e:
                error = str(e)
                bad += 1

            row = {
                "name": name,
                "url": url,
                "final_url": final_url,
                "status": status,
                "ok": status == 200,
                "error": error,
            }
            with open(out_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    if clean_bad and bad:
        cleaned = {k: v for k, v in url_map.items() if v}
        with open(out_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                if not row.get("ok"):
                    cleaned.pop(row.get("name"), None)
        with open(url_map_path, "w", encoding="utf-8") as f:
            json.dump(cleaned, f, ensure_ascii=False, indent=2)

    return {"total": total, "ok": ok, "bad": bad, "out": out_path, "clean_bad": clean_bad}

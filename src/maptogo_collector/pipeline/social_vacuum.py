import json
import os
from datetime import datetime, timedelta, timezone


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def vacuum_youtube_jsonl(path: str, ttl_days: int, out_path: str | None = None) -> dict:
    if not os.path.exists(path):
        return {"kept": 0, "dropped": 0, "out": out_path or path}

    out_path = out_path or path
    ttl = timedelta(days=max(ttl_days, 1))
    now = datetime.now(timezone.utc)

    kept = 0
    dropped = 0

    if os.path.exists(out_path):
        os.remove(out_path)

    with open(path, "r", encoding="utf-8") as f_in, open(out_path, "a", encoding="utf-8") as f_out:
        for line in f_in:
            if not line.strip():
                continue
            row = json.loads(line)
            fetched_at = _parse_dt(row.get("fetched_at"))
            if not fetched_at:
                dropped += 1
                continue
            if now - fetched_at <= ttl:
                f_out.write(json.dumps(row, ensure_ascii=False) + "\n")
                kept += 1
            else:
                dropped += 1

    return {"kept": kept, "dropped": dropped, "out": out_path}

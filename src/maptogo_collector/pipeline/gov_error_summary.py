import json
import os
from collections import Counter, defaultdict


def summarize_gov_errors(path: str) -> dict:
    if not os.path.exists(path):
        return {"total": 0, "by_error": {}, "by_host": {}}

    by_error = Counter()
    by_host = Counter()

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            err = row.get("error") or "unknown"
            by_error[err] += 1
            url = row.get("url") or ""
            host = ""
            if "://" in url:
                host = url.split("://", 1)[-1].split("/", 1)[0]
            if host:
                by_host[host] += 1

    return {
        "total": sum(by_error.values()),
        "by_error": dict(by_error),
        "by_host": dict(by_host),
    }


import os
import json
from .config import settings


def ensure_dirs():
    os.makedirs(os.path.join(settings.DATA_DIR, "raw"), exist_ok=True)
    os.makedirs(os.path.join(settings.DATA_DIR, "curated"), exist_ok=True)
    os.makedirs(os.path.join(settings.DATA_DIR, "media", "commons"), exist_ok=True)
    os.makedirs(os.path.join(settings.DATA_DIR, "media", "pexels"), exist_ok=True)


def write_json(path: str, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def append_jsonl(path: str, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
import json
import os

from ..utils.validate import validate_spot_record


def clean_spots_jsonl(in_path: str, out_path: str) -> dict:
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    total = 0
    kept = 0
    dropped = 0

    with open(in_path, "r", encoding="utf-8") as f_in, open(out_path, "a", encoding="utf-8") as f_out:
        for line in f_in:
            line = line.strip()
            if not line:
                continue
            total += 1
            spot = json.loads(line)
            spot, errors = validate_spot_record(spot)
            if errors:
                dropped += 1
                continue
            f_out.write(json.dumps(spot, ensure_ascii=False) + "\n")
            kept += 1

    return {"total": total, "kept": kept, "dropped": dropped, "out": out_path}

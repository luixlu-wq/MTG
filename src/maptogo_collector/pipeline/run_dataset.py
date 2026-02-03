import os
import json
from ..config import settings
from ..utils.dataset import spot_to_instructions


def generate_instruction_jsonl():
    spots_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    out_path = os.path.join(settings.DATA_DIR, "curated", "instruction.jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    n_spots = 0
    n_samples = 0

    with open(spots_jsonl, "r", encoding="utf-8") as f_in, open(out_path, "a", encoding="utf-8") as f_out:
        for line in f_in:
            line = line.strip()
            if not line:
                continue
            spot = json.loads(line)
            n_spots += 1
            samples = spot_to_instructions(spot)
            for s in samples:
                s["meta"] = {"lang": "zh"}
                f_out.write(json.dumps(s, ensure_ascii=False) + "\n")
                n_samples += 1

    return {"spots": n_spots, "samples": n_samples, "out": out_path}

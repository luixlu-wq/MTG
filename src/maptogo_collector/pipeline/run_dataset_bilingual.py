import os
import json
import asyncio

from ..config import settings
from ..utils.dataset import spot_to_instructions
from ..clients.ollama import ollama_chat

SYSTEM_EN = (
    "You are Map-to-go, a tour guide assistant. "
    "Write natural English. Do not invent facts. "
    "Keep the JSON block exactly the same schema as the source."
)


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


async def zh_to_en_sample(sample: dict, model: str) -> dict:
    msgs = sample["messages"]
    user_zh = msgs[1]["content"]
    asst_zh = msgs[2]["content"]

    prompt = (
        "Translate the USER and ASSISTANT to English with a friendly tour-guide tone.\n"
        "IMPORTANT:\n"
        "- Keep the JSON block exactly as-is (do not translate keys or values inside JSON).\n"
        "- Only translate natural language outside the JSON block.\n"
        "- Return ONLY JSON with keys: user_en, assistant_en.\n\n"
        "USER:\n"
        f"{user_zh}\n\n"
        "ASSISTANT:\n"
        f"{asst_zh}"
    )

    en = await ollama_chat(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_EN},
            {"role": "user", "content": prompt},
        ],
        temperature=0.1
    )

    parsed = _extract_json(en) or {}
    user_en = parsed.get("user_en") or user_zh
    asst_en = parsed.get("assistant_en") or en

    return {
        "messages": [
            {"role": "system", "content": SYSTEM_EN},
            {"role": "user", "content": user_en},
            {"role": "assistant", "content": asst_en},
        ],
        "meta": {"lang": "en", "source_lang": "zh"}
    }


async def generate_bilingual(model: str):
    spots_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    out_zh = os.path.join(settings.DATA_DIR, "curated", "instruction_zh.jsonl")
    out_en = os.path.join(settings.DATA_DIR, "curated", "instruction_en.jsonl")

    os.makedirs(os.path.dirname(out_zh), exist_ok=True)
    for p in (out_zh, out_en):
        if os.path.exists(p):
            os.remove(p)

    zh_samples = []
    with open(spots_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            spot = json.loads(line)
            zh_samples.extend(spot_to_instructions(spot))

    with open(out_zh, "a", encoding="utf-8") as f:
        for s in zh_samples:
            s["meta"] = {"lang": "zh"}
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    sem = asyncio.Semaphore(3)

    async def _one(s):
        async with sem:
            return await zh_to_en_sample(s, model)

    tasks = [_one(s) for s in zh_samples]
    en_samples = []
    for coro in asyncio.as_completed(tasks):
        en_samples.append(await coro)

    with open(out_en, "a", encoding="utf-8") as f:
        for s in en_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    return {"zh": len(zh_samples), "en": len(en_samples), "model": model, "out_zh": out_zh, "out_en": out_en}

import csv
import json
import os
import time
from typing import Iterable

import httpx

from ..config import settings


HF_DATASETS_SERVER = "https://datasets-server.huggingface.co"


def _uniq(items: Iterable[str]) -> list[str]:
    seen = set()
    out = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _get_api():
    try:
        from huggingface_hub import HfApi
    except Exception as e:  # pragma: no cover
        raise RuntimeError(
            "huggingface_hub is required. Install with: pip install huggingface_hub"
        ) from e
    return HfApi()


def _rate_limit(rps: float):
    if rps <= 0:
        return
    time.sleep(1.0 / rps)


def _retry_get(url: str, params: dict, attempts: int, rps: float) -> dict:
    last_err = None
    for _ in range(max(1, attempts)):
        try:
            _rate_limit(rps)
            r = httpx.get(url, params=params, timeout=30.0)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last_err = e
            time.sleep(0.5)
    raise last_err


def _fetch_splits(dataset: str, attempts: int, rps: float) -> list[dict]:
    url = f"{HF_DATASETS_SERVER}/splits"
    data = _retry_get(url, {"dataset": dataset}, attempts, rps)
    return data.get("splits") or []


def _fetch_first_rows(dataset: str, config: str, split: str, attempts: int, rps: float) -> dict:
    url = f"{HF_DATASETS_SERVER}/first-rows"
    return _retry_get(url, {"dataset": dataset, "config": config, "split": split}, attempts, rps)


def _fetch_rows(dataset: str, config: str, split: str, length: int = 5, attempts: int = 3, rps: float = 1.0) -> dict:
    url = f"{HF_DATASETS_SERVER}/rows"
    return _retry_get(
        url,
        {
            "dataset": dataset,
            "config": config,
            "split": split,
            "offset": 0,
            "length": max(1, min(length, 100)),
        },
        attempts,
        rps,
    )


def build_hf_tourism_report(
    out_path: str,
    keywords: list[str],
    per_keyword: int = 20,
    max_datasets: int = 100,
    max_models: int = 100,
    sample_rows: int = 5,
    csv_path: str | None = None,
    rps: float | None = None,
    retry_attempts: int | None = None,
    full_csv_samples: bool = False,
) -> dict:
    api = _get_api()
    rps = settings.HF_REQUESTS_PER_SEC if rps is None else rps
    retry_attempts = settings.HF_RETRY_ATTEMPTS if retry_attempts is None else retry_attempts

    ds_ids = []
    model_ids = []
    for kw in keywords:
        ds_ids.extend([d.id for d in api.list_datasets(search=kw, limit=per_keyword, cardData=True)])
        model_ids.extend([m.id for m in api.list_models(search=kw, limit=per_keyword, cardData=True)])

    ds_ids = _uniq(ds_ids)[:max_datasets]
    model_ids = _uniq(model_ids)[:max_models]

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)

    csv_file = None
    csv_writer = None
    if csv_path:
        os.makedirs(os.path.dirname(csv_path), exist_ok=True)
        csv_file = open(csv_path, "w", encoding="utf-8", newline="")
        csv_writer = csv.DictWriter(
            csv_file,
            fieldnames=[
                "type",
                "id",
                "author",
                "downloads",
                "likes",
                "tags",
                "pipeline_tag",
                "error",
                "splits",
                "sample_row_preview",
            ],
        )
        csv_writer.writeheader()

    # Datasets
    for ds_id in ds_ids:
        try:
            info = api.dataset_info(ds_id, full=True)
        except Exception as e:
            row = {"type": "dataset", "id": ds_id, "error": str(e)}
            with open(out_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if csv_writer:
                csv_writer.writerow(row)
            continue

        row = {
            "type": "dataset",
            "id": info.id,
            "author": info.author,
            "downloads": getattr(info, "downloads", None),
            "likes": getattr(info, "likes", None),
            "tags": getattr(info, "tags", None),
            "cardData": getattr(info, "cardData", None),
        }
        try:
            splits = _fetch_splits(info.id, retry_attempts, rps)
            row["splits"] = splits
            if splits:
                config = splits[0]["config"]
                split = splits[0]["split"]
                try:
                    row["sample_rows"] = _fetch_rows(info.id, config, split, length=sample_rows, attempts=retry_attempts, rps=rps)
                except Exception:
                    row["sample_rows"] = _fetch_first_rows(info.id, config, split, retry_attempts, rps)
        except Exception as e:
            row["error"] = str(e)

        with open(out_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        if csv_writer:
            splits_preview = None
            sample_preview = None
            if row.get("splits"):
                splits_preview = ",".join(
                    [f"{s.get('config')}:{s.get('split')}" for s in row.get("splits", [])][:5]
                )
            if row.get("sample_rows"):
                try:
                    rows = (row.get("sample_rows") or {}).get("rows") or []
                    if rows:
                        dump = json.dumps(rows[0].get("row"), ensure_ascii=False)
                        sample_preview = dump if full_csv_samples else dump[:500]
                except Exception:
                    sample_preview = None
            csv_writer.writerow({
                "type": "dataset",
                "id": info.id,
                "author": info.author,
                "downloads": getattr(info, "downloads", None),
                "likes": getattr(info, "likes", None),
                "tags": getattr(info, "tags", None),
                "pipeline_tag": None,
                "error": row.get("error"),
                "splits": splits_preview,
                "sample_row_preview": sample_preview,
            })

    # Models
    for model_id in model_ids:
        try:
            info = api.model_info(model_id, full=True)
        except Exception as e:
            row = {"type": "model", "id": model_id, "error": str(e)}
            with open(out_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if csv_writer:
                csv_writer.writerow(row)
            continue

        row = {
            "type": "model",
            "id": info.id,
            "author": info.author,
            "downloads": getattr(info, "downloads", None),
            "likes": getattr(info, "likes", None),
            "tags": getattr(info, "tags", None),
            "pipeline_tag": getattr(info, "pipeline_tag", None),
            "cardData": getattr(info, "cardData", None),
        }
        with open(out_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        if csv_writer:
            csv_writer.writerow({
                "type": "model",
                "id": info.id,
                "author": info.author,
                "downloads": getattr(info, "downloads", None),
                "likes": getattr(info, "likes", None),
                "tags": getattr(info, "tags", None),
                "pipeline_tag": getattr(info, "pipeline_tag", None),
                "error": None,
                "splits": None,
                "sample_row_preview": None,
            })

    if csv_file:
        csv_file.close()

    return {"datasets": len(ds_ids), "models": len(model_ids), "out": out_path, "csv": csv_path}

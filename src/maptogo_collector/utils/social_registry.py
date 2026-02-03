import json
import os


def load_social_registry(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        return {}
    return data


def get_registry_for_spot(registry: dict, spot_name: str) -> dict:
    if not registry:
        return {}
    if spot_name in registry:
        return registry.get(spot_name) or {}
    # soft match
    for k, v in registry.items():
        if k and (k in spot_name or spot_name in k):
            return v or {}
    return {}

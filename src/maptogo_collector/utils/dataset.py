import json
import random


def _safe_list(x):
    return x if isinstance(x, list) else []


def _pick_pois(pois, types, k=5):
    cand = [p for p in pois if p.get("type") in types]
    random.shuffle(cand)
    return cand[:k]


def spot_to_instructions(spot: dict) -> list[dict]:
    name = spot.get("name")
    province = spot.get("province") or ""
    text = spot.get("text_zh") or {}
    intro = text.get("short_intro") or ""
    highlights = _safe_list(text.get("highlights"))

    pois = spot.get("pois") or []
    toilets = _pick_pois(pois, {"toilets"}, k=3)
    hotels = _pick_pois(pois, {"hotel"}, k=3)
    food = _pick_pois(pois, {"restaurant"}, k=5)
    viewpoints = _pick_pois(pois, {"viewpoint", "attraction"}, k=6)

    system = (
        "你是 Map-to-go 的中文导游助手。"
        "你必须基于给定景区资料回答，避免编造。"
        "回答末尾输出严格 JSON（字段固定），方便 App 解析。"
    )

    samples = []

    samples.append({
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": f"介绍一下{province}{name}，用导游口吻，告诉我最值得看的点。"},
            {"role": "assistant", "content": (
                f"{intro}\n\n"
                + ("\n".join(f"- {h}" for h in highlights[:5]) if highlights else "")
                + "\n\n```json\n"
                + json.dumps({
                    "spot": name,
                    "intent": "intro",
                    "top_highlights": highlights[:5],
                    "next_action": "ask_duration"
                }, ensure_ascii=False, indent=2)
                + "\n```"
            )}
        ]
    })

    samples.append({
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": f"我只有2小时，正在{province}{name}入口附近。请给我一条不走回头路的参观路线。"},
            {"role": "assistant", "content": (
                "下面是一个2小时紧凑路线（以你当前位置为起点，尽量不走回头路）。\n\n"
                "```json\n"
                + json.dumps({
                    "spot": name,
                    "intent": "route_plan",
                    "duration_minutes": 120,
                    "waypoints": [{"name": p.get("name"), "type": p.get("type")} for p in viewpoints[:5]],
                    "toilets_nearby": [{"name": t.get("name")} for t in toilets],
                    "notes": ["尽量沿主游线推进", "人多时优先去开阔点拍照"]
                }, ensure_ascii=False, indent=2)
                + "\n```"
            )}
        ]
    })

    visited = [p.get("name") for p in viewpoints[:2] if p.get("name")]
    samples.append({
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": f"我已经看过 {visited}，接下来推荐新的地方，不要重复。"},
            {"role": "assistant", "content": (
                "好的，我会避开你已经看过的点，推荐新的方向。\n\n"
                "```json\n"
                + json.dumps({
                    "spot": name,
                    "intent": "avoid_repeats",
                    "visited": visited,
                    "recommended_next": [{"name": p.get("name"), "type": p.get("type")} for p in viewpoints[2:6]]
                }, ensure_ascii=False, indent=2)
                + "\n```"
            )}
        ]
    })

    samples.append({
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": f"在{name}附近有什么餐馆和住宿推荐？优先离我近、评价好。"},
            {"role": "assistant", "content": (
                "我先给你一组“就近优先”的建议（如果你告诉我预算/口味/是否自驾，我能再精确筛选）。\n\n"
                "```json\n"
                + json.dumps({
                    "spot": name,
                    "intent": "nearby_reco",
                    "restaurants": [{"name": r.get("name")} for r in food[:5]],
                    "hotels": [{"name": h.get("name")} for h in hotels[:3]],
                    "toilets": [{"name": t.get("name")} for t in toilets[:3]]
                }, ensure_ascii=False, indent=2)
                + "\n```"
            )}
        ]
    })

    return samples

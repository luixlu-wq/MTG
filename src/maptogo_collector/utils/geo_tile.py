import math


def tile_key(lat: float, lon: float, precision: int = 10) -> str:
    # precision=10 => 0.1 degree tiles (~11km)
    return f"{math.floor(lat * precision)}_{math.floor(lon * precision)}"


def neighbor_tiles(lat: float, lon: float, precision: int = 10, radius: int = 2) -> list[str]:
    base_x = math.floor(lat * precision)
    base_y = math.floor(lon * precision)
    keys = []
    for dx in range(-radius, radius + 1):
        for dy in range(-radius, radius + 1):
            keys.append(f"{base_x + dx}_{base_y + dy}")
    return keys

from datetime import datetime, timezone
from ..utils.hash import stable_fingerprint
from ..db import get_spot_fingerprint

def compute_spot_fingerprint(name: str, province: str | None, listed_year: int | None) -> str:
    return stable_fingerprint({
        "name": name.strip(),
        "province": (province or "").strip(),
        "listed_year": listed_year
    })

def should_refresh(spot_id: str, new_fp: str, force: bool = False) -> bool:
    if force:
        return True
    old = get_spot_fingerprint(spot_id)
    return (old is None) or (old != new_fp)

def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
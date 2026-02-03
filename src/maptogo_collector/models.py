from pydantic import BaseModel, Field
from typing import Any


class Geo(BaseModel):
    lat: float
    lon: float
    confidence: float = 0.7
    source: str = "unknown"


class MediaItem(BaseModel):
    source: str
    title: str
    url: str
    license: str | None = None
    local_path: str | None = None
    mime: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class Spot(BaseModel):
    id: str
    name: str
    province: str | None = None
    grade: str = "5A"
    listed_year: int | None = None

    geo: Geo | None = None
    text_zh: dict[str, Any] = Field(default_factory=dict)
    pois: list[dict[str, Any]] = Field(default_factory=list)
    media: list[MediaItem] = Field(default_factory=list)

    sources: dict[str, Any] = Field(default_factory=dict)

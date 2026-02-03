from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATA_DIR: str = "./data"
    USER_AGENT: str = "MapToGoCollector/0.1 (contact: you@example.com)"

    # Master list sources
    MCT_5A_URL: str = "https://zwfw.mct.gov.cn/wycx/5ajlyjq/"
    WIKI_5A_PAGE_ZH: str = "中国AAAAA级旅游景区"

    # Enrichment sources
    OVERPASS_URL: str = "https://overpass-api.de/api/interpreter"
    COMMONS_API: str = "https://commons.wikimedia.org/w/api.php"

    # Media
    COMMONS_DOWNLOAD: bool = True
    PEXELS_API_KEY: str = ""
    PEXELS_DOWNLOAD: bool = False

    # Runtime
    REQUESTS_PER_SEC: float = 1.0
    MAX_SPOTS: int = 0  # 0 means no limit

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATA_DIR: str = "./data"
    USER_AGENT: str = "MapToGoCollector/0.1 (contact: you@example.com)"

    # Master list sources
    MCT_5A_URL: str = "https://zwfw.mct.gov.cn/wycx/5ajlyjq/"
    WIKI_5A_PAGE_ZH: str = "中国AAAAA级旅游景区"

    # Enrichment sources
    OVERPASS_URL: str = "https://overpass-api.de/api/interpreter"
    OVERPASS_URLS: str = ""
    OVERPASS_SKIP_ERRORS: bool = True
    COMMONS_API: str = "https://commons.wikimedia.org/w/api.php"
    OPENVERSE_URL: str = "https://api.openverse.engineering"
    OPENVERSE_LICENSES: str = ""
    MEDIA_SOURCES: str = "commons,openverse,flickr,europeana,nasa,met"
    FLICKR_API_KEY: str = ""
    FLICKR_LICENSES: str = "4,5,7,8,9,10"
    EUROPEANA_API_KEY: str = ""
    EUROPEANA_SEARCH_URL: str = "https://api.europeana.eu/record/v2/search.json"
    EUROPEANA_REUSABILITY: str = "open"
    NASA_API_KEY: str = ""
    GOV_SOURCES_PATH: str = "./data/raw/gov_sources.json"
    GOV_BUREAUS_PATH: str = "./data/raw/gov_bureaus.json"
    GOV_REQUESTS_PER_SEC: float = 0.5
    GOV_ERROR_LOG: str = "./data/raw/gov_errors.jsonl"
    GOV_ALLOWED_DOMAINS: str = "gov.cn;mct.gov.cn;culturetourism.gov.cn"
    HF_KEYWORDS_PATH: str = "./data/raw/hf_keywords.json"
    HF_REQUESTS_PER_SEC: float = 1.0
    HF_RETRY_ATTEMPTS: int = 3

    # Media
    COMMONS_DOWNLOAD: bool = True
    PEXELS_API_KEY: str = ""
    PEXELS_DOWNLOAD: bool = False
    YOUTUBE_API_KEY: str = ""
    YOUTUBE_REGION: str = "CN"
    YOUTUBE_LANG: str = "zh-Hans"
    YOUTUBE_TTL_DAYS: int = 90
    TIKTOK_CLIENT_KEY: str = ""
    TIKTOK_ACCESS_TOKEN: str = ""
    WIKIDATA_SPARQL_URL: str = "https://query.wikidata.org/sparql"
    WIKIDATA_SPARQL_URLS: str = ""
    WIKIDATA_SPARQL_ENABLED: bool = True
    WIKIDATA_BATCH_ENABLED: bool = True
    WIKIDATA_SPARQL_LOOSE: bool = True

    # Runtime
    REQUESTS_PER_SEC: float = 1.0
    MAX_SPOTS: int = 0  # 0 means no limit

    class Config:
        env_file = ".env"
        extra = "ignore"

    def __init__(self, **values):
        super().__init__(**values)
        # Treat empty/None as no limit.
        if isinstance(self.MAX_SPOTS, str) and not self.MAX_SPOTS.strip():
            self.MAX_SPOTS = 0
        if self.MAX_SPOTS is None:
            self.MAX_SPOTS = 0


settings = Settings()

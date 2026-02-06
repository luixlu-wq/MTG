# maptogo-data-collector

Collects, enriches, and curates data for Chinese 5A scenic attractions. The pipeline pulls the official 5A list, enriches with Wikipedia/OSM/Wikidata, optionally adds media, and generates training datasets and RAG indexes.

## Quick Start (Windows)
```powershell
cd maptogo-data-collector
python -m venv venv
.\venv\Scripts\activate
pip install -U pip
pip install -e .
```

Run a crawl:
```powershell
python -m maptogo_collector crawl
```

## Full Setup (Windows)
```powershell
cd maptogo-data-collector
python -m venv venv
.\venv\Scripts\activate
pip install -U pip
pip install -e .
```

If you plan to use the Hugging Face report or any network features, ensure you have internet access and install dependencies:
```powershell
pip install -r requirements.txt
```

## Recommended First Run
1) Clean existing data (optional):
```powershell
python -m maptogo_collector clean-spots
```
2) Build the official 5A list + enrich:
```powershell
python -m maptogo_collector crawl
```
3) Generate training dataset:
```powershell
python -m maptogo_collector make-dataset
```

## Recommended Detail Enrichment Flow
1) Crawl and build base data:
```powershell
python -m maptogo_collector crawl
```
2) Wikidata batch + merge:
```powershell
python -m maptogo_collector wikidata-batch --max-spots 200
python -m maptogo_collector wikidata-merge --replace
```
3) Backfill details from Wikidata + Wikipedia:
```powershell
python -m maptogo_collector details-backfill --replace
python -m maptogo_collector details-backfill-wikipedia --replace
```
4) Derive routes/attractions from geo + POIs:
```powershell
python -m maptogo_collector details-derive --replace
```

## Project Structure
- `src/maptogo_collector/clients/` source clients (MCT, Wikipedia, OSM, Wikidata, media, social APIs)
- `src/maptogo_collector/pipeline/` orchestration + batch jobs
- `data/curated/` curated outputs (`spots.jsonl`, datasets)
- `data/raw/` raw inputs (e.g., `tripcom_urls.json`, social outputs)
- `data/media/` downloaded media (Commons/Pexels)

## Data Sources
Canonical:
- MCT 5A list: `https://zwfw.mct.gov.cn/wycx/5ajlyjq/`

Enrichment:
- Wikipedia (zh)
- OpenStreetMap Overpass
- Wikidata (API + SPARQL batch)

Social (official APIs only):
- YouTube Data API
- TikTok Display API (authorized user only)
- Xiaohongshu/Rednote: partner access required

## CLI Commands
All commands are invoked via:
```powershell
python -m maptogo_collector <command> [options]
```
Each command writes a log file to `maptogo-data-collector/log/<command>-<timestamp>.log`.

### Core Crawl
```powershell
python -m maptogo_collector crawl
python -m maptogo_collector crawl --force
python -m maptogo_collector crawl --skip-osm
```
Outputs: `data/curated/spots.jsonl`
Use `--skip-osm` when Overpass is timing out or blocked. By default, Overpass errors are skipped to keep the crawl running.
When enabled, the crawl logs `osm_skip enabled (Overpass disabled)` once at start.

### Government Source Registry
1) Add province/city bureau URLs (official only):
```json
{
  "bureaus": [
    {"name": "安徽省文化和旅游厅", "url": "https://<prov_bureau>/"}
  ]
}
```
2) Build registry (spot → gov URLs):
```powershell
python -m maptogo_collector gov-registry-build
```
3) Validate registry against whitelist:
```powershell
python -m maptogo_collector gov-validate
```
Outputs:
- `data/raw/gov_sources_report.jsonl`
4) Run crawl to merge official bureau content into `text_zh.details`:
```powershell
python -m maptogo_collector crawl
```

### Clean Existing Spots
```powershell
python -m maptogo_collector clean-spots
```
Outputs: `data/curated/spots.cleaned.jsonl`

### Wikidata Batch + Merge
```powershell
python -m maptogo_collector wikidata-batch --max-spots 200
python -m maptogo_collector wikidata-merge
python -m maptogo_collector wikidata-merge --replace
python -m maptogo_collector wikidata-merge --replace --no-backup
```
Outputs:
- `data/raw/wikidata_batch.jsonl`
- `data/curated/spots.wikidata.jsonl` (or `spots.jsonl` if `--replace`)
Note: batch uses SPARQL first; if empty, it falls back to Wikidata API search (label-based).

### Details Backfill (No Crawl)
```powershell
python -m maptogo_collector details-backfill
python -m maptogo_collector details-backfill --replace
python -m maptogo_collector details-backfill-wikipedia
python -m maptogo_collector details-backfill-wikipedia --replace
```
Outputs:
- `data/curated/spots.details.jsonl`
- `data/curated/spots.details.wiki.jsonl`

### Details Derive (Routes + Attractions)
Derives travel routes and attraction waypoints from existing `geo` + `pois`.
```powershell
python -m maptogo_collector details-derive
python -m maptogo_collector details-derive --replace
```
Outputs:
- `data/curated/spots.details.derived.jsonl`

### Wikidata Backfill
```powershell
python -m maptogo_collector wikidata-backfill
python -m maptogo_collector wikidata-backfill --replace
python -m maptogo_collector wikidata-backfill --replace --no-backup
```
Outputs: `data/curated/spots.backfill.jsonl` (or `spots.jsonl` if `--replace`)

### Social Collection
```powershell
python -m maptogo_collector social-collect --max-spots 50 --youtube-per-spot 3
python -m maptogo_collector social-vacuum --ttl-days 90
python -m maptogo_collector youtube-channels --max-spots 200 --channels-per-spot 3
python -m maptogo_collector social-registry-update
python -m maptogo_collector social-registry-update --dry-run
```
Outputs:
- `data/raw/social/youtube.jsonl`
- `data/raw/social/tiktok.jsonl`

### Pictures / Media Collection
Collects open-licensed images and stores license + attribution with each media item.

Sources:
- Wikimedia Commons (category + file search)
- Openverse (license-filtered)
- Flickr (CC/PD licenses via API)
- Europeana (open cultural heritage; API key required)
- NASA Image & Video Library (public domain)
- The Met Open Access (public domain)

Run:
```powershell
python -m maptogo_collector media-collect --max-spots 50
python -m maptogo_collector media-collect --max-spots 50 --per-source 8
python -m maptogo_collector media-collect --min-attribution
python -m maptogo_collector media-collect --replace
```

Outputs:
- `data/curated/spots.media.jsonl`
- Downloads to `data/media/commons/` (Commons), optional Pexels videos to `data/media/pexels/`

Notes:
- `--min-attribution` keeps only items that include license + creator/credit.
- `--replace` will back up `spots.jsonl` then overwrite it with media-enriched output.
- `MEDIA_SOURCES` controls which providers run (comma/semicolon list). Set to `commons,flickr,europeana,nasa,met` if Openverse is unstable.
- Risky to scrape at scale (manual only; likely anti-bot if automated): PublicDomainPictures.net, StockSnap.io, Gratisography.

Media schema (example):
```json
{
  "source": "commons",
  "title": "File:Huangshan_Sunrise.jpg",
  "url": "https://commons.wikimedia.org/wiki/File:Huangshan_Sunrise.jpg",
  "image_url": "https://upload.wikimedia.org/...",
  "license": "cc-by-sa-4.0",
  "creator": "Example Photographer",
  "credit": "Example Photographer / Wikimedia Commons",
  "attribution": "Example Photographer, CC BY-SA 4.0",
  "local_path": "data/media/commons/Huangshan_Sunrise.jpg"
}
```
- `data/raw/youtube_channels.jsonl`
- `data/raw/social_registry.json`

### Media Collection (Open License)
Collects open-license image URLs + attribution (no downloads).
```powershell
python -m maptogo_collector media-collect --max-spots 50 --per-source 6
python -m maptogo_collector media-collect --min-attribution
python -m maptogo_collector media-collect --replace
```
Outputs:
- `data/curated/spots.media.jsonl` (or `spots.jsonl` if `--replace`)

### Hugging Face Hub Report
```powershell
python -m maptogo_collector hf-report
python -m maptogo_collector hf-report --full-csv-samples
```
Outputs:
- `data/raw/hf_tourism_report.jsonl`
- `data/raw/hf_tourism_report.csv`

### Dataset Generation
```powershell
python -m maptogo_collector make-dataset
python -m maptogo_collector make-dataset-bilingual --model qwen2.5:14b-instruct
```
Outputs:
- `data/curated/instruction.jsonl`
- `data/curated/instruction_zh.jsonl`
- `data/curated/instruction_en.jsonl`

### RAG Index
```powershell
python -m maptogo_collector rag-build
python -m maptogo_collector rag-query "黄山" 30.13 118.16
```
Outputs:
- `data/chroma_db/`

## Environment Variables (.env)
Create `maptogo-data-collector/.env` with any of the following:
```ini
USER_AGENT=MapToGoCollector/0.1 (contact: you@example.com)
REQUESTS_PER_SEC=1.0
MAX_SPOTS=0

# Media
COMMONS_DOWNLOAD=true
PEXELS_API_KEY=
PEXELS_DOWNLOAD=false
OPENVERSE_URL=https://api.openverse.engineering
OPENVERSE_LICENSES=by,by-sa,cc0,pdm,cc-by-nc,cc-by-nc-sa,cc-by-nd,cc-by-nc-nd
MEDIA_SOURCES=commons,openverse,flickr,europeana,nasa,met
FLICKR_API_KEY=
FLICKR_LICENSES=4,5,7,8,9,10
EUROPEANA_API_KEY=
EUROPEANA_SEARCH_URL=https://api.europeana.eu/record/v2/search.json
EUROPEANA_REUSABILITY=open
NASA_API_KEY=

# YouTube
YOUTUBE_API_KEY=
YOUTUBE_REGION=CN
YOUTUBE_LANG=zh-Hans
YOUTUBE_TTL_DAYS=90

# TikTok (Display API)
TIKTOK_CLIENT_KEY=
TIKTOK_ACCESS_TOKEN=

# Wikidata SPARQL
WIKIDATA_SPARQL_URL=https://query.wikidata.org/sparql
WIKIDATA_SPARQL_URLS=https://query.wikidata.org/sparql
WIKIDATA_SPARQL_ENABLED=true
WIKIDATA_BATCH_ENABLED=true
WIKIDATA_SPARQL_LOOSE=true

# Overpass (OSM)
OVERPASS_URL=https://overpass-api.de/api/interpreter
OVERPASS_URLS=https://overpass-api.de/api/interpreter;https://overpass.kumi.systems/api/interpreter;https://overpass.nchc.org.tw/api/interpreter
OVERPASS_SKIP_ERRORS=true

# Government sources
GOV_SOURCES_PATH=./data/raw/gov_sources.json
GOV_BUREAUS_PATH=./data/raw/gov_bureaus.json
GOV_REQUESTS_PER_SEC=0.5
GOV_ERROR_LOG=./data/raw/gov_errors.jsonl
GOV_ALLOWED_DOMAINS=gov.cn;mct.gov.cn;culturetourism.gov.cn

# Hugging Face
HF_KEYWORDS_PATH=./data/raw/hf_keywords.json
HF_REQUESTS_PER_SEC=1.0
HF_RETRY_ATTEMPTS=3
```
Note: `OVERPASS_SKIP_ERRORS` defaults to true even if not set.

## Input Files
Optional:
- `data/raw/tripcom_urls.json` (manual URL map for Trip.com pages)
  ```json
  {"黄山风景区":"https://www.trip.com/travel-guide/attraction/..."}
  ```
- `data/raw/social_registry.json` (manual social mapping)
  ```json
  {"黄山风景区":{"youtube_channel_id":"UCxxx","youtube_query":"黄山风景区 官方"}}
  ```
- `data/raw/gov_sources.json` (government/open data sources for deep details)
  ```json
  {
    "黄山风景区": {
      "urls": [
        "https://<prov_or_city_tourism_bureau>/huangshan.html"
      ]
    }
  }
  ```
- `data/raw/gov_bureaus.json` (bureau index for bulk registry build)
  ```json
  {
    "bureaus": [
      {"name": "安徽省文化和旅游厅", "url": "https://<prov_bureau>/"}
    ]
  }
  ```
- `data/raw/gov_bureaus_missing_report.md` (manual gap report; optional)
- `data/raw/hf_keywords.json` (Hugging Face search keywords)
  ```json
  {"keywords": ["旅行", "旅游", "导游", "景区", "5A", "ChinaTravel"]}
  ```

## Data Schema (spots.jsonl)
Each line is a JSON object like:
```json
{
  "id": "mct_5a:安徽:黄山风景区",
  "name": "黄山风景区",
  "province": "安徽",
  "grade": "5A",
  "listed_year": 2007,
  "geo": {"lat": 30.133, "lon": 118.166, "confidence": 0.85, "source": "osm_overpass_scored"},
  "text_zh": {
    "short_intro": "...",
    "highlights": ["..."],
    "details": {
      "history": ["..."],
      "culture": ["..."],
      "logistics": ["..."],
      "mythology": ["..."],
      "location": {"lat": 30.133, "lon": 118.166},
      "attractions": [{"name": "...", "type": "viewpoint", "lat": 30.1, "lon": 118.1}],
      "routes": [
        {
          "name": "short",
          "duration_minutes": 120,
          "waypoints": [{"name": "...", "type": "viewpoint"}],
          "quality": {"waypoint_count": 3, "distance_m": 2400}
        }
      ]
    }
  },
  "pois": [{"name": "...", "type": "viewpoint"}],
  "media": [{"source": "wikimedia_commons", "title": "File:...", "url": "..."}],
  "sources": {"mct": {"url": "..."}, "wikidata": {"id": "Q..."}},
  "fingerprint": "...",
  "content_fingerprint": "...",
  "updated_at": "2026-02-03T00:00:00+00:00"
}
```

## Notes & Limits
- YouTube/TikTok must use official APIs; TikTok Display API only returns authorized user videos.
- OSM data is ODbL; Wikidata is CC0. Track licensing for downstream use.
- If `spots.jsonl` looks polluted (e.g. “评定年度”), run `clean-spots` and re-crawl.

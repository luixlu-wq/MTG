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

### Core Crawl
```powershell
python -m maptogo_collector crawl
python -m maptogo_collector crawl --force
```
Outputs: `data/curated/spots.jsonl`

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
- `data/raw/youtube_channels.jsonl`
- `data/raw/social_registry.json`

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
  "text_zh": {"short_intro": "...", "highlights": ["..."]},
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

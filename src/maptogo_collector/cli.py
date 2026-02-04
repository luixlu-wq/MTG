import os
import json
import typer
from rich import print

from .config import settings
from .pipeline.run import run_all
from .pipeline.run_dataset import generate_instruction_jsonl
from .pipeline.clean_spots import clean_spots_jsonl
from .pipeline.social_collect import collect_social
from .pipeline.wikidata_batch import batch_wikidata_by_label
from .pipeline.merge_wikidata_batch import merge_wikidata_batch
from .pipeline.social_vacuum import vacuum_youtube_jsonl
from .pipeline.youtube_channels import discover_youtube_channels
from .pipeline.update_social_registry import update_social_registry_from_youtube
from .pipeline.backfill_wikidata_website import backfill_wikidata_official_website
from .pipeline.validate_tripcom_urls import validate_tripcom_urls
from .pipeline.backfill_details import backfill_details_from_wikidata
from .pipeline.backfill_wikipedia_details import backfill_details_from_wikipedia
from .pipeline.derive_travel_details import derive_travel_details
from .pipeline.gov_registry_builder import build_gov_sources_registry
from .pipeline.gov_validate import validate_gov_sources
from .pipeline.gov_error_summary import summarize_gov_errors
from .pipeline.hf_tourism_report import build_hf_tourism_report

app = typer.Typer(add_completion=False)


@app.command()
def crawl(force: bool = typer.Option(False, help="Force refresh everything and rewrite outputs.")):
    import asyncio
    out = asyncio.run(run_all(force=force))
    print(f"[green]Crawl done.[/green] JSONL: {out}")


@app.command()
def make_dataset():
    stats = generate_instruction_jsonl()
    print(f"[green]Dataset done.[/green] {stats}")


@app.command()
def make_dataset_bilingual(model: str = typer.Option("qwen2.5:14b-instruct", help="Ollama model name")):
    import asyncio
    from .pipeline.run_dataset_bilingual import generate_bilingual
    stats = asyncio.run(generate_bilingual(model=model))
    print(f"[green]Bilingual dataset done.[/green] {stats}")


@app.command()
def clean_spots(
    in_path: str = typer.Option(None, help="Input spots.jsonl path"),
    out_path: str = typer.Option(None, help="Output cleaned jsonl path"),
):
    in_path = in_path or os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    out_path = out_path or os.path.join(settings.DATA_DIR, "curated", "spots.cleaned.jsonl")
    stats = clean_spots_jsonl(in_path, out_path)
    print(f"[green]Clean done.[/green] {stats}")


@app.command()
def social_collect(
    max_spots: int = typer.Option(0, help="Limit number of spots (0 = all)."),
    youtube_per_spot: int = typer.Option(3, help="YouTube videos per spot."),
):
    import asyncio
    stats = asyncio.run(collect_social(max_spots=max_spots, youtube_per_spot=youtube_per_spot))
    print(f"[green]Social collect done.[/green] {stats}")


@app.command()
def wikidata_batch(max_spots: int = typer.Option(0, help="Limit number of spots (0 = all).")):
    import asyncio
    stats = asyncio.run(batch_wikidata_by_label(max_spots=max_spots))
    print(f"[green]Wikidata batch done.[/green] {stats}")


@app.command()
def wikidata_merge(
    spots_in: str = typer.Option(None, help="Input spots.jsonl path"),
    wikidata_batch: str = typer.Option(None, help="Wikidata batch jsonl path"),
    spots_out: str = typer.Option(None, help="Output merged jsonl path"),
    replace: bool = typer.Option(False, help="Replace spots.jsonl with merged output."),
    backup: bool = typer.Option(True, help="Backup spots.jsonl before replace (use --no-backup to skip)."),
    refresh_fingerprint: bool = typer.Option(True, help="Recompute fingerprint fields."),
):
    spots_in = spots_in or os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    wikidata_batch = wikidata_batch or os.path.join(settings.DATA_DIR, "raw", "wikidata_batch.jsonl")
    spots_out = spots_out or os.path.join(settings.DATA_DIR, "curated", "spots.wikidata.jsonl")
    stats = merge_wikidata_batch(
        spots_in,
        wikidata_batch,
        spots_out,
        refresh_fingerprint=refresh_fingerprint,
    )
    if replace:
        import datetime as _dt
        if backup and os.path.exists(spots_in):
            stamp = _dt.datetime.now().strftime("%Y%m%d%H%M%S")
            backup_path = f"{spots_in}.bak.{stamp}"
            os.replace(spots_in, backup_path)
        os.replace(spots_out, spots_in)
    print(f"[green]Wikidata merge done.[/green] {stats}")


@app.command()
def social_vacuum(
    path: str = typer.Option(None, help="YouTube jsonl path"),
    ttl_days: int = typer.Option(None, help="TTL days (override config)"),
    out_path: str = typer.Option(None, help="Output path (default overwrite)"),
):
    path = path or os.path.join(settings.DATA_DIR, "raw", "social", "youtube.jsonl")
    ttl_days = ttl_days or settings.YOUTUBE_TTL_DAYS
    stats = vacuum_youtube_jsonl(path, ttl_days=ttl_days, out_path=out_path)
    print(f"[green]Social vacuum done.[/green] {stats}")


@app.command()
def youtube_channels(
    max_spots: int = typer.Option(0, help="Limit number of spots (0 = all)."),
    channels_per_spot: int = typer.Option(3, help="Channels per spot."),
):
    import asyncio
    stats = asyncio.run(discover_youtube_channels(max_spots=max_spots, channels_per_spot=channels_per_spot))
    print(f"[green]YouTube channels done.[/green] {stats}")


@app.command()
def social_registry_update(
    youtube_channels: str = typer.Option(None, help="YouTube channels jsonl path"),
    registry_path: str = typer.Option(None, help="Registry json path"),
    dry_run: bool = typer.Option(False, help="Do not write changes."),
):
    youtube_channels = youtube_channels or os.path.join(settings.DATA_DIR, "raw", "youtube_channels.jsonl")
    registry_path = registry_path or os.path.join(settings.DATA_DIR, "raw", "social_registry.json")
    stats = update_social_registry_from_youtube(youtube_channels, registry_path, dry_run=dry_run)
    print(f"[green]Social registry update done.[/green] {stats}")


@app.command()
def wikidata_backfill(
    spots_in: str = typer.Option(None, help="Input spots.jsonl path"),
    spots_out: str = typer.Option(None, help="Output jsonl path"),
    replace: bool = typer.Option(False, help="Replace spots.jsonl with backfilled output."),
    backup: bool = typer.Option(True, help="Backup spots.jsonl before replace (use --no-backup to skip)."),
):
    spots_in = spots_in or os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    spots_out = spots_out or os.path.join(settings.DATA_DIR, "curated", "spots.backfill.jsonl")
    stats = backfill_wikidata_official_website(spots_in, spots_out)
    if replace:
        import datetime as _dt
        if backup and os.path.exists(spots_in):
            stamp = _dt.datetime.now().strftime("%Y%m%d%H%M%S")
            backup_path = f"{spots_in}.bak.{stamp}"
            os.replace(spots_in, backup_path)
        os.replace(spots_out, spots_in)
    print(f"[green]Wikidata backfill done.[/green] {stats}")


@app.command()
def tripcom_validate(
    url_map: str = typer.Option(None, help="Trip.com url map json path"),
    out_path: str = typer.Option(None, help="Output report jsonl path"),
    timeout_sec: float = typer.Option(20.0, help="HTTP timeout seconds"),
    clean_bad: bool = typer.Option(False, help="Remove bad URLs from tripcom_urls.json"),
):
    import asyncio
    url_map = url_map or os.path.join(settings.DATA_DIR, "raw", "tripcom_urls.json")
    out_path = out_path or os.path.join(settings.DATA_DIR, "raw", "tripcom_urls_report.jsonl")
    stats = asyncio.run(validate_tripcom_urls(url_map, out_path, timeout_sec=timeout_sec, clean_bad=clean_bad))
    print(f"[green]Trip.com validate done.[/green] {stats}")


@app.command()
def details_backfill(
    spots_in: str = typer.Option(None, help="Input spots.jsonl path"),
    wikidata_batch: str = typer.Option(None, help="Wikidata batch jsonl path"),
    spots_out: str = typer.Option(None, help="Output jsonl path"),
    replace: bool = typer.Option(False, help="Replace spots.jsonl with backfilled output."),
    backup: bool = typer.Option(True, help="Backup spots.jsonl before replace (use --no-backup to skip)."),
):
    spots_in = spots_in or os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    wikidata_batch = wikidata_batch or os.path.join(settings.DATA_DIR, "raw", "wikidata_batch.jsonl")
    spots_out = spots_out or os.path.join(settings.DATA_DIR, "curated", "spots.details.jsonl")
    stats = backfill_details_from_wikidata(spots_in, wikidata_batch, spots_out)
    if replace:
        import datetime as _dt
        if backup and os.path.exists(spots_in):
            stamp = _dt.datetime.now().strftime("%Y%m%d%H%M%S")
            backup_path = f"{spots_in}.bak.{stamp}"
            os.replace(spots_in, backup_path)
        os.replace(spots_out, spots_in)
    print(f"[green]Details backfill done.[/green] {stats}")


@app.command()
def details_backfill_wikipedia(
    spots_in: str = typer.Option(None, help="Input spots.jsonl path"),
    spots_out: str = typer.Option(None, help="Output jsonl path"),
    replace: bool = typer.Option(False, help="Replace spots.jsonl with backfilled output."),
    backup: bool = typer.Option(True, help="Backup spots.jsonl before replace (use --no-backup to skip)."),
):
    spots_in = spots_in or os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    spots_out = spots_out or os.path.join(settings.DATA_DIR, "curated", "spots.details.wiki.jsonl")
    stats = backfill_details_from_wikipedia(spots_in, spots_out)
    if replace:
        import datetime as _dt
        if backup and os.path.exists(spots_in):
            stamp = _dt.datetime.now().strftime("%Y%m%d%H%M%S")
            backup_path = f"{spots_in}.bak.{stamp}"
            os.replace(spots_in, backup_path)
        os.replace(spots_out, spots_in)
    print(f"[green]Details backfill (Wikipedia) done.[/green] {stats}")


@app.command()
def details_derive(
    spots_in: str = typer.Option(None, help="Input spots.jsonl path"),
    spots_out: str = typer.Option(None, help="Output jsonl path"),
    replace: bool = typer.Option(False, help="Replace spots.jsonl with derived output."),
    backup: bool = typer.Option(True, help="Backup spots.jsonl before replace (use --no-backup to skip)."),
):
    spots_in = spots_in or os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    spots_out = spots_out or os.path.join(settings.DATA_DIR, "curated", "spots.details.derived.jsonl")
    stats = derive_travel_details(spots_in, spots_out)
    if replace:
        import datetime as _dt
        if backup and os.path.exists(spots_in):
            stamp = _dt.datetime.now().strftime("%Y%m%d%H%M%S")
            backup_path = f"{spots_in}.bak.{stamp}"
            os.replace(spots_in, backup_path)
        os.replace(spots_out, spots_in)
    print(f"[green]Details derive done.[/green] {stats}")


@app.command()
def gov_registry_build(
    spots_in: str = typer.Option(None, help="Input spots.jsonl path"),
    bureaus_path: str = typer.Option(None, help="Gov bureaus json path"),
    out_path: str = typer.Option(None, help="Output gov_sources.json path"),
    max_spots: int = typer.Option(0, help="Limit number of spots (0 = all)."),
):
    import asyncio
    spots_in = spots_in or os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    bureaus_path = bureaus_path or settings.GOV_BUREAUS_PATH
    out_path = out_path or settings.GOV_SOURCES_PATH
    stats = asyncio.run(build_gov_sources_registry(spots_in, bureaus_path, out_path, max_spots=max_spots))
    print(f"[green]Gov registry build done.[/green] {stats}")


@app.command()
def gov_validate(
    gov_sources: str = typer.Option(None, help="Gov sources json path"),
    out_path: str = typer.Option(None, help="Output report jsonl path"),
):
    gov_sources = gov_sources or settings.GOV_SOURCES_PATH
    out_path = out_path or os.path.join(settings.DATA_DIR, "raw", "gov_sources_report.jsonl")
    stats = validate_gov_sources(gov_sources, out_path)
    print(f"[green]Gov validate done.[/green] {stats}")


@app.command()
def gov_error_summary(
    path: str = typer.Option(None, help="Gov error log jsonl path"),
):
    path = path or settings.GOV_ERROR_LOG
    stats = summarize_gov_errors(path)
    print(f"[green]Gov error summary done.[/green] {stats}")


@app.command()
def hf_report(
    out_path: str = typer.Option(None, help="Output jsonl path"),
    csv_path: str = typer.Option(None, help="Output csv path"),
    per_keyword: int = typer.Option(20, help="Results per keyword"),
    max_datasets: int = typer.Option(100, help="Max datasets"),
    max_models: int = typer.Option(100, help="Max models"),
    sample_rows: int = typer.Option(5, help="Sample rows per dataset split"),
    keywords_path: str = typer.Option(None, help="Keywords json path"),
    rps: float = typer.Option(None, help="Requests per second (datasets-server)"),
    retry_attempts: int = typer.Option(None, help="Retry attempts for datasets-server"),
    full_csv_samples: bool = typer.Option(False, help="Write full sample rows to CSV"),
):
    out_path = out_path or os.path.join(settings.DATA_DIR, "raw", "hf_tourism_report.jsonl")
    csv_path = csv_path or os.path.join(settings.DATA_DIR, "raw", "hf_tourism_report.csv")
    keywords_path = keywords_path or settings.HF_KEYWORDS_PATH
    keywords = ["旅行", "旅游", "导游", "景区", "5A", "ChinaTravel"]
    if keywords_path and os.path.exists(keywords_path):
        try:
            with open(keywords_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                keywords = data.get("keywords") or keywords
        except Exception:
            pass
    stats = build_hf_tourism_report(
        out_path=out_path,
        keywords=keywords,
        per_keyword=per_keyword,
        max_datasets=max_datasets,
        max_models=max_models,
        sample_rows=sample_rows,
        csv_path=csv_path,
        rps=rps,
        retry_attempts=retry_attempts,
        full_csv_samples=full_csv_samples,
    )
    print(f"[green]HF report done.[/green] {stats}")


@app.command()
def rag_build():
    from .rag.index_chroma import build_chroma
    spots_jsonl = os.path.join(settings.DATA_DIR, "curated", "spots.jsonl")
    out_dir = os.path.join(settings.DATA_DIR, "chroma_db")
    info = build_chroma(spots_jsonl, out_dir, collection_name="maptogo_5a")
    print(f"[green]RAG index built.[/green] {info}")


@app.command()
def rag_query(q: str, lat: float, lon: float, k: int = 5, max_dist_m: int = 50000):
    from .rag.index_chroma import query_with_geo
    chroma_dir = os.path.join(settings.DATA_DIR, "chroma_db")
    hits = query_with_geo(chroma_dir, q, lat, lon, k=k, max_dist_m=max_dist_m)
    for h in hits:
        meta = h["meta"]
        print(f"- {meta.get('province','')}{meta.get('name','')}  dist={int(h['distance_m'])}m conf={meta.get('geo_conf')}")


if __name__ == "__main__":
    app()

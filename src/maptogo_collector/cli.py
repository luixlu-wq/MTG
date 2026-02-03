import os
import typer
from rich import print

from .config import settings
from .pipeline.run import run_all
from .pipeline.run_dataset import generate_instruction_jsonl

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

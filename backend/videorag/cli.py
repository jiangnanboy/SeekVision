"""
VideoRAG CLI — terminal commands.
Usage:
    videorag index ./photos/
    videorag query "find person"
    videorag serve --port 8000
"""
import os
import sys
import json
import click


@click.group()
@click.version_option(version="0.4.2", prog_name="videorag")
def cli():
    pass


@cli.command()
@click.argument("path")
@click.option("--fps", default=1, help="Frames per second for video")
@click.option("--store", default="sqlite", help="Vector store: sqlite, chroma, qdrant")
@click.option("--detector", default=None, help="Detector: yolo, grounding-dino")
@click.option("--domain", default=None, help="Domain hint")
def index(path, fps, store, detector, domain):
    from videorag import VideoRAG
    kwargs = {"store": store}
    if domain:
        kwargs["domain_hint"] = domain
    if detector and detector == "grounding-dino":
        from videorag.detectors.grounding_dino import GroundingDINODetector
        kwargs["detector"] = GroundingDINODetector()
    rag = VideoRAG(**kwargs)
    rag.index(path, fps=fps)


@cli.command()
@click.argument("text", required=False)
@click.option("--reference", "-r", default=None, help="Reference image path")
@click.option("--top-k", "-k", default=5, help="Number of results")
@click.option("--format", "fmt", default="text", help="Output: text, json")
def query(text, reference, top_k, fmt):
    from videorag import VideoRAG
    rag = VideoRAG()
    if reference:
        results = rag.query(reference=reference, top_k=top_k)
    elif text:
        results = rag.query(text=text, top_k=top_k)
    else:
        click.echo("Provide query text or --reference image")
        return
    if fmt == "json":
        click.echo(json.dumps(results, indent=2))
    else:
        for i, r in enumerate(results, 1):
            path = os.path.basename(r.get("image_path", ""))
            line = f"  {i}. {path} — score: {r['score']:.4f} | {r['label']}"
            if r.get("timestamp"):
                line += f" | t={r['timestamp']}"
            click.echo(line)


@cli.command()
@click.option("--query", "-q", "query_text", required=True, help="Query text")
@click.option("--save", "-s", default="./output", help="Save annotated images")
@click.option("--top-k", "-k", default=5, help="Number of results")
def show(query_text, save, top_k):
    from videorag import VideoRAG
    rag = VideoRAG()
    results = rag.query(text=query_text, top_k=top_k)
    rag.show(results, save=save)


@cli.command()
def status():
    from videorag import VideoRAG
    rag = VideoRAG()
    click.echo(f"Backend: {rag._backend.name} | Regions: {rag.count()} | Store: {rag._store_type}")


@cli.command()
@click.confirmation_option(prompt="Clear all indexed data?")
def clear():
    from videorag import VideoRAG
    rag = VideoRAG()
    rag.clear()


@cli.command()
@click.option("--host", default="0.0.0.0", help="Server host")
@click.option("--port", default=8000, help="Server port")
def serve(host, port):
    from videorag import serve as start_server
    start_server(host=host, port=port)


def main():
    cli()


if __name__ == "__main__":
    main()

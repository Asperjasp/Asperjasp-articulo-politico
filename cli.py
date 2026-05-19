#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

import click

import config as cfg
from pipeline.downloader import download
from pipeline.transcriber import transcribe
from pipeline.diarizer import diarize
from pipeline.aligner import align
from pipeline.metadata import build_metadata
from pipeline.formatter import format_transcripts
from pipeline import indexer
from pipeline.site_builder import build_index_html, build_transcript_html


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_-]+", "_", text)


@click.group()
def cli():
    pass


@cli.command("transcribe")
@click.option("--url", required=True, help="YouTube URL of the interview")
@click.option("--candidate", required=True, help="Full name of the candidate")
@click.option("--medium", required=True, help="Media outlet name (e.g. 'Noticias Caracol')")
@click.option("--date", required=True, help="Interview date (YYYY-MM-DD)")
@click.option("--type", "interview_type", default="entrevista", show_default=True,
              help="Interview type: entrevista, debate, rueda-de-prensa")
@click.option("--party", default="", help="Candidate's party name")
@click.option("--running-mate", default="", help="Running mate / formula vicepresidencial")
@click.option("--interviewer", default="", help="Interviewer name if known")
@click.option("--speaker-map", default=None,
              help='JSON mapping of pyannote labels to names e.g. \'{"SPEAKER_00":"Entrevistador","SPEAKER_01":"ADE"}\'')
@click.option("--skip-diarization", is_flag=True, default=False,
              help="Skip speaker diarization (faster, no speaker labels)")
@click.option("--openai-key", default=None, help="OpenAI API key (overrides .env)")
@click.option("--hf-token", default=None, help="HuggingFace token (overrides .env)")
@click.option("--output-dir", default="transcripts", show_default=True, help="Output directory")
@click.option("--audio-dir", default="audio", show_default=True, help="Temp audio directory")
def transcribe_cmd(
    url, candidate, medium, date, interview_type, party, running_mate, interviewer,
    speaker_map, skip_diarization, openai_key, hf_token, output_dir, audio_dir
):
    """Download, transcribe, diarize, and format a YouTube interview."""
    openai_key = openai_key or cfg.OPENAI_API_KEY
    hf_token = hf_token or cfg.HF_TOKEN

    if not openai_key:
        click.echo("ERROR: OPENAI_API_KEY not set. Use --openai-key or add to .env", err=True)
        sys.exit(1)

    if not skip_diarization and not hf_token:
        click.echo("ERROR: HF_TOKEN not set. Use --hf-token, add to .env, or --skip-diarization", err=True)
        sys.exit(1)

    parsed_speaker_map = json.loads(speaker_map) if speaker_map else None

    click.echo(f"Downloading audio from: {url}")
    dl = download(url, audio_dir)
    click.echo(f"Audio saved: {dl['audio_path']} ({dl['duration_seconds']}s)")

    click.echo("Transcribing with OpenAI Whisper API...")
    segments = transcribe(dl["audio_path"], openai_key)
    click.echo(f"Got {len(segments)} segments")

    diarization = []
    if not skip_diarization:
        click.echo("Running speaker diarization (pyannote, CPU)...")
        diarization = diarize(dl["audio_path"], hf_token)
        click.echo(f"Diarization: {len(diarization)} speaker turns detected")

    interactive = parsed_speaker_map is None and not skip_diarization
    aligned = align(segments, diarization, speaker_map=parsed_speaker_map, interactive=interactive)

    interview_info = {
        "candidate": candidate,
        "medium": medium,
        "date": date,
        "type": interview_type,
        "party": party,
        "running_mate": running_mate,
        "interviewer": interviewer,
        "url": url,
        "channel": dl.get("channel", medium),
        "duration_seconds": dl.get("duration_seconds", 0),
        "youtube_title": dl.get("title", ""),
    }
    metadata = build_metadata(interview_info)

    slug = f"{_slugify(candidate)}_{_slugify(medium)}_{date.replace('-', '')}"
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    raw_output = {
        "interview_info": interview_info,
        "metadata": {
            "headline": metadata["headline"],
            "named_entities": metadata["named_entities"],
            "bias_context": metadata["bias_context"],
            "schema_org": metadata["schema_org"],
        },
        "segments": aligned,
    }
    json_file = out_path / f"{slug}.json"
    json_file.write_text(json.dumps(raw_output, ensure_ascii=False, indent=2), encoding="utf-8")

    templates_dir = str(Path(__file__).parent / "templates")
    formatted = format_transcripts(aligned, metadata, templates_dir)

    substack_file = out_path / f"{slug}.substack.md"
    medium_file = out_path / f"{slug}.medium.md"
    substack_file.write_text(formatted["substack"], encoding="utf-8")
    medium_file.write_text(formatted["medium"], encoding="utf-8")

    # Auto-register in central index
    indexer.register(str(json_file), interview_info, metadata)

    click.echo(f"\nDone.")
    click.echo(f"  Substack: {substack_file}")
    click.echo(f"  Medium:   {medium_file}")
    click.echo(f"  Raw JSON: {json_file}")
    click.echo(f"  Run 'python cli.py publish' to push to GitHub Pages + HuggingFace")


@cli.command("publish")
@click.option("--docs-dir", default="docs", show_default=True, help="GitHub Pages output dir")
@click.option("--transcripts-dir", default="transcripts", show_default=True)
@click.option("--hf-token", default=None, help="HuggingFace token (overrides .env)")
@click.option("--skip-hf", is_flag=True, default=False, help="Skip HuggingFace upload")
@click.option("--skip-github", is_flag=True, default=False, help="Skip GitHub Pages site build")
def publish_cmd(docs_dir, transcripts_dir, hf_token, skip_hf, skip_github):
    """Build GitHub Pages site and push dataset to HuggingFace."""
    hf_token = hf_token or cfg.HF_TOKEN
    docs_path = Path(docs_dir)
    transcripts_path = Path(transcripts_dir)

    index = indexer.load()
    if not index["entries"]:
        click.echo("No transcripts in index. Run 'transcribe' first.")
        return

    click.echo(f"Publishing {len(index['entries'])} transcript(s)...")

    if not skip_github:
        click.echo("\n[1/2] Building GitHub Pages site...")
        build_index_html(index, docs_path)
        for entry in index["entries"]:
            json_path = transcripts_path / entry["json_file"]
            if json_path.exists():
                build_transcript_html(str(json_path), docs_path)
        click.echo(f"Site built in {docs_dir}/  →  commit and push to deploy")
        _write_github_action()

    if not skip_hf:
        if not hf_token:
            click.echo("\nSkipping HuggingFace: HF_TOKEN not set (use --hf-token or add to .env)")
        else:
            click.echo("\n[2/2] Pushing to HuggingFace dataset...")
            from pipeline.hf_publisher import push_to_huggingface
            push_to_huggingface(transcripts_dir, hf_token)

    click.echo("\nPublish complete.")
    click.echo("  GitHub Pages: commit docs/ and push → site auto-deploys")
    click.echo("  Substack:     paste from transcripts/*.substack.md")
    click.echo("  Medium:       paste from transcripts/*.medium.md")


def _write_github_action():
    """Create .github/workflows/pages.yml for auto-deploy on push."""
    action_path = Path(".github/workflows/pages.yml")
    action_path.parent.mkdir(parents=True, exist_ok=True)
    if action_path.exists():
        return
    action_path.write_text("""name: Deploy to GitHub Pages
on:
  push:
    branches: [main]
    paths:
      - 'docs/**'
permissions:
  contents: read
  pages: write
  id-token: write
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/configure-pages@v4
      - uses: actions/upload-pages-artifact@v3
        with:
          path: docs/
      - id: deployment
        uses: actions/deploy-pages@v4
""", encoding="utf-8")
    print("Created .github/workflows/pages.yml")


@cli.command("list")
@click.option("--transcripts-dir", default="transcripts", show_default=True)
def list_transcripts(transcripts_dir):
    """List all completed transcripts from the central index."""
    index = indexer.load()
    if not index["entries"]:
        click.echo("No transcripts indexed yet.")
        return
    click.echo(f"\n{'Date':<12} {'Candidate':<30} {'Medium':<25} {'Duration'}")
    click.echo("-" * 80)
    for e in index["entries"]:
        click.echo(f"{e['date']:<12} {e['candidate']:<30} {e['medium']:<25} {e['duration_formatted']}")


if __name__ == "__main__":
    cli()

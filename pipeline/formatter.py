import json
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from config import TIMESTAMP_HEADING_INTERVAL


def _ts(seconds: float) -> str:
    """Convert seconds to HH:MM:SS string."""
    s = int(seconds)
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return f"{h:02d}:{m:02d}:{sec:02d}"


def _group_into_blocks(aligned_segments: list[dict]) -> list[dict]:
    """Group consecutive same-speaker segments, adding timestamp headings every N seconds."""
    blocks = []
    last_heading_at = -TIMESTAMP_HEADING_INTERVAL

    for seg in aligned_segments:
        needs_heading = (seg["start"] - last_heading_at) >= TIMESTAMP_HEADING_INTERVAL

        if needs_heading:
            blocks.append({"type": "heading", "timestamp": _ts(seg["start"])})
            last_heading_at = seg["start"]

        # Merge with previous block if same speaker and no heading break
        if (blocks and blocks[-1].get("type") == "turn"
                and blocks[-1]["speaker"] == seg["speaker"]
                and not needs_heading):
            blocks[-1]["text"] += " " + seg["text"]
        else:
            blocks.append({
                "type": "turn",
                "speaker": seg["speaker"],
                "timestamp": _ts(seg["start"]),
                "text": seg["text"],
            })

    return blocks


def format_transcripts(
    aligned_segments: list[dict],
    metadata: dict,
    templates_dir: str,
) -> dict[str, str]:
    """Render aligned transcript into Substack and Medium Markdown. Returns {format: content}."""
    env = Environment(
        loader=FileSystemLoader(templates_dir),
        autoescape=False,
        keep_trailing_newline=True,
    )
    env.filters["ts"] = _ts

    blocks = _group_into_blocks(aligned_segments)

    context = {
        "headline": metadata["headline"],
        "named_entities": metadata["named_entities"],
        "bias_context": metadata["bias_context"],
        "schema_org_json": metadata["schema_org_json"],
        "blocks": blocks,
    }

    return {
        "substack": env.get_template("substack.md.j2").render(**context),
        "medium": env.get_template("medium.md.j2").render(**context),
    }

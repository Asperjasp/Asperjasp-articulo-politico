import json
from datetime import datetime, timezone
from pathlib import Path


INDEX_FILE = Path("transcripts/index.json")
TOOL_REPO = "https://github.com/Asperjasp/Asperjasp-articulo-politico"


def _load_index() -> dict:
    if INDEX_FILE.exists():
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    return {
        "title": "Debates y Entrevistas Políticas Colombia 2026 — Transcripciones Canónicas",
        "description": (
            "Archivo centralizado de transcripciones verbatim de entrevistas y debates "
            "políticos colombianos. Generado automáticamente con Whisper API + pyannote. "
            "Actualizado dentro de los 15 días posteriores a cada transmisión."
        ),
        "tool_repo": TOOL_REPO,
        "methodology": (
            "Descarga de audio via yt-dlp → Transcripción OpenAI Whisper API (whisper-1, es) "
            "→ Diarización pyannote/speaker-diarization-3.1 → Publicación multi-plataforma"
        ),
        "last_updated": "",
        "entries": [],
    }


def register(transcript_json_path: str, interview_info: dict, metadata: dict) -> None:
    """Add or update an entry in the central index."""
    index = _load_index()
    slug = Path(transcript_json_path).stem

    # Remove existing entry for same slug
    index["entries"] = [e for e in index["entries"] if e["slug"] != slug]

    entry = {
        "slug": slug,
        "candidate": interview_info["candidate"],
        "medium": interview_info["medium"],
        "date": interview_info["date"],
        "type": interview_info.get("type", "entrevista"),
        "party": interview_info.get("party", ""),
        "url_source": interview_info.get("url", ""),
        "duration_formatted": metadata["bias_context"]["duration_formatted"],
        "duration_seconds": metadata["bias_context"]["duration_seconds"],
        "headline": metadata["headline"],
        "json_file": Path(transcript_json_path).name,
        "substack_file": Path(transcript_json_path).stem + ".substack.md",
        "medium_file": Path(transcript_json_path).stem + ".medium.md",
        "transcribed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    index["entries"].append(entry)
    index["entries"].sort(key=lambda e: (e["date"], e["candidate"]))
    index["last_updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)
    INDEX_FILE.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Index updated: {len(index['entries'])} entries")


def load() -> dict:
    return _load_index()

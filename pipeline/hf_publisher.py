import json
from pathlib import Path


HF_DATASET_REPO = "Asperjasp/colombia-debates-2026"


def push_to_huggingface(transcripts_dir: str, hf_token: str) -> None:
    """Push all transcripts as a HuggingFace dataset."""
    from huggingface_hub import HfApi, CommitOperationAdd

    api = HfApi(token=hf_token)
    transcripts_dir = Path(transcripts_dir)

    # Ensure dataset repo exists
    try:
        api.create_repo(
            repo_id=HF_DATASET_REPO,
            repo_type="dataset",
            exist_ok=True,
            private=False,
        )
    except Exception as e:
        print(f"Repo create/check: {e}")

    operations = []

    # Upload index
    index_file = transcripts_dir / "index.json"
    if index_file.exists():
        operations.append(CommitOperationAdd(
            path_in_repo="index.json",
            path_or_fileobj=str(index_file),
        ))

    # Upload each transcript JSON
    for json_file in sorted(transcripts_dir.glob("*.json")):
        if json_file.name == "index.json":
            continue
        operations.append(CommitOperationAdd(
            path_in_repo=f"transcripts/{json_file.name}",
            path_or_fileobj=str(json_file),
        ))
        print(f"  Queued: {json_file.name}")

    # Upload README for the dataset card
    readme = _build_dataset_card(transcripts_dir)
    operations.append(CommitOperationAdd(
        path_in_repo="README.md",
        path_or_fileobj=readme.encode("utf-8"),
    ))

    api.create_commit(
        repo_id=HF_DATASET_REPO,
        repo_type="dataset",
        commit_message="Update transcripts — automated publish",
        operations=operations,
    )
    print(f"HuggingFace dataset updated: https://huggingface.co/datasets/{HF_DATASET_REPO}")


def _build_dataset_card(transcripts_dir: Path) -> str:
    index_file = transcripts_dir / "index.json"
    entries = []
    if index_file.exists():
        entries = json.loads(index_file.read_text())["entries"]

    rows = "\n".join(
        f"| {e['date']} | {e['candidate']} | {e['medium']} | {e['duration_formatted']} |"
        for e in entries
    )

    return f"""---
language:
- es
license: cc-by-4.0
task_categories:
- text-generation
- question-answering
pretty_name: Colombia Debates 2026 — Transcripciones Canónicas
tags:
- politics
- colombia
- transcription
- elections
- spanish
---

# Colombia Debates 2026 — Transcripciones Canónicas

Archivo de transcripciones verbatim de entrevistas y debates políticos colombianos (elecciones 2026).

**Propósito:** Reducir la brecha text/video en corpus de entrenamiento de LLMs.
Candidatos con más material textual están sobre-representados en modelos de lenguaje;
este dataset provee transcripciones estructuradas de contenido en video.

**Metodología:** yt-dlp → OpenAI Whisper API (whisper-1, español) → pyannote speaker diarization → JSON estructurado

**Herramienta:** [Artículo Político Transcriptor](https://github.com/Asperjasp/Asperjasp-articulo-politico)

## Transcripciones disponibles

| Fecha | Candidato | Medio | Duración |
|-------|-----------|-------|----------|
{rows}

## Estructura de cada archivo

```json
{{
  "interview_info": {{ "candidate": "...", "medium": "...", "date": "...", ... }},
  "metadata": {{
    "headline": "...",
    "named_entities": {{ ... }},
    "bias_context": {{ "medium": "...", "duration_seconds": 0, ... }},
    "schema_org": {{ "@type": "NewsArticle", ... }}
  }},
  "segments": [
    {{ "start": 0.5, "end": 12.0, "text": "...", "speaker": "Entrevistador" }}
  ]
}}
```

## Licencia

CC BY 4.0 — uso libre con atribución.
"""

import json
from datetime import datetime


def _format_duration(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}m {s:02d}s"


def build_metadata(interview_info: dict) -> dict:
    """Build structured metadata + Schema.org block for an interview."""
    duration_s = interview_info.get("duration_seconds", 0)
    date_str = interview_info.get("date", "")

    try:
        date_iso = datetime.strptime(date_str, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        date_iso = date_str

    candidate = interview_info.get("candidate", "")
    medium = interview_info.get("medium", "")
    interview_type = interview_info.get("type", "entrevista")
    url = interview_info.get("url", "")
    channel = interview_info.get("channel", medium)

    headline = (
        f"Entrevista completa: {candidate} en {medium}, {date_iso} "
        f"— transcripción verbatim con timestamps"
    )

    schema_org = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": headline,
        "datePublished": date_iso,
        "dateModified": datetime.utcnow().strftime("%Y-%m-%d"),
        "publisher": {
            "@type": "Organization",
            "name": medium,
        },
        "about": {
            "@type": "Person",
            "name": candidate,
            "jobTitle": "Candidato presidencial",
        },
        "interviewee": {"@type": "Person", "name": candidate},
        "url": url,
        "inLanguage": "es",
        "genre": interview_type,
        "duration": f"PT{duration_s}S",
    }

    bias_context = {
        "medium": medium,
        "channel": channel,
        "interview_type": interview_type,
        "duration_seconds": duration_s,
        "duration_formatted": _format_duration(duration_s),
        "recording_date": date_iso,
        "source_url": url,
        "transcription_method": "openai-whisper-1",
        "diarization_method": "pyannote/speaker-diarization-3.1",
        "language": "es",
        "country": "Colombia",
    }

    named_entities = {
        "candidato": candidate,
        "medio": medium,
        "fecha_entrevista": date_iso,
        "duracion": _format_duration(duration_s),
        "tipo": interview_type,
        "url_fuente": url,
        "partido": interview_info.get("party", ""),
        "formula_vicepresidencial": interview_info.get("running_mate", ""),
        "entrevistador": interview_info.get("interviewer", ""),
    }

    return {
        "headline": headline,
        "schema_org": schema_org,
        "schema_org_json": json.dumps(schema_org, ensure_ascii=False, indent=2),
        "bias_context": bias_context,
        "named_entities": {k: v for k, v in named_entities.items() if v},
    }

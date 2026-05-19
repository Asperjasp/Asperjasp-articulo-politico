def _dominant_speaker(seg_start: float, seg_end: float, diarization: list[dict]) -> str:
    """Return the speaker with the most overlap in the given time range."""
    seg_duration = seg_end - seg_start
    if seg_duration <= 0:
        return "UNKNOWN"

    overlap: dict[str, float] = {}
    for d in diarization:
        overlap_start = max(seg_start, d["start"])
        overlap_end = min(seg_end, d["end"])
        if overlap_end > overlap_start:
            speaker = d["speaker"]
            overlap[speaker] = overlap.get(speaker, 0) + (overlap_end - overlap_start)

    if not overlap:
        return "UNKNOWN"
    return max(overlap, key=overlap.get)


def prompt_speaker_labels(speakers: set[str]) -> dict[str, str]:
    """Interactively ask user to name each detected speaker. Returns mapping dict."""
    print("\nDetected speakers:")
    mapping = {}
    for speaker in sorted(speakers):
        label = input(f"  Label for {speaker} (e.g. 'Entrevistador' or 'ADE'): ").strip()
        mapping[speaker] = label or speaker
    return mapping


def align(
    segments: list[dict],
    diarization: list[dict],
    speaker_map: dict[str, str] | None = None,
    interactive: bool = True,
) -> list[dict]:
    """Merge transcript segments with speaker labels. Returns list of {start, end, text, speaker}."""
    if not diarization:
        return [{**s, "speaker": "SPEAKER"} for s in segments]

    raw_speakers = {d["speaker"] for d in diarization}

    if speaker_map is None:
        if interactive:
            speaker_map = prompt_speaker_labels(raw_speakers)
        else:
            speaker_map = {s: s for s in raw_speakers}

    result = []
    for seg in segments:
        raw = _dominant_speaker(seg["start"], seg["end"], diarization)
        result.append({
            "start": seg["start"],
            "end": seg["end"],
            "text": seg["text"],
            "speaker": speaker_map.get(raw, raw),
        })

    return result

import os
from pathlib import Path
from pydub import AudioSegment
from openai import OpenAI
from config import WHISPER_API_LIMIT_MB, CHUNK_OVERLAP_SECONDS


def _split_audio(audio_path: str) -> list[str]:
    """Split WAV into <25MB chunks with overlap. Returns list of chunk paths."""
    file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)

    if file_size_mb <= WHISPER_API_LIMIT_MB:
        return [audio_path]

    audio = AudioSegment.from_wav(audio_path)
    # Fraction of total duration that fits in one 25MB chunk (with 10% safety margin)
    max_duration_ms = int(len(audio) * (WHISPER_API_LIMIT_MB / file_size_mb) * 0.9)
    overlap_ms = CHUNK_OVERLAP_SECONDS * 1000

    base = Path(audio_path)
    chunks = []
    i = 0
    start = 0

    while start < len(audio):
        end = min(start + max_duration_ms, len(audio))
        chunk = audio[start:end]
        chunk_path = str(base.parent / f"{base.stem}_chunk{i:03d}.wav")
        chunk.export(chunk_path, format="wav")
        chunks.append(chunk_path)

        if end >= len(audio):
            break  # reached the end — stop

        start = end - overlap_ms
        i += 1

    total_mb = sum(os.path.getsize(c) / (1024 * 1024) for c in chunks)
    print(f"Split into {len(chunks)} chunks ({total_mb:.1f}MB total)")
    return chunks


def transcribe(audio_path: str, api_key: str) -> list[dict]:
    """Transcribe audio with OpenAI Whisper API. Returns list of {start, end, text} segments."""
    client = OpenAI(api_key=api_key)
    chunks = _split_audio(audio_path)
    all_segments = []
    time_offset = 0.0

    for idx, chunk_path in enumerate(chunks):
        print(f"  Transcribing chunk {idx + 1}/{len(chunks)}: {Path(chunk_path).name}")
        with open(chunk_path, "rb") as f:
            response = client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                language="es",
                response_format="verbose_json",
                timestamp_granularities=["segment"],
            )

        for seg in response.segments:
            all_segments.append({
                "start": round(seg.start + time_offset, 3),
                "end": round(seg.end + time_offset, 3),
                "text": seg.text.strip(),
            })

        # Advance offset by chunk duration minus overlap (skip for last chunk)
        if idx < len(chunks) - 1:
            chunk_audio = AudioSegment.from_wav(chunk_path)
            time_offset += len(chunk_audio) / 1000.0 - CHUNK_OVERLAP_SECONDS

        # Clean up temp chunk files (keep original)
        if chunk_path != audio_path:
            Path(chunk_path).unlink(missing_ok=True)

    return all_segments

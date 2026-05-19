import subprocess
import json
import os
from pathlib import Path


def download(url: str, output_dir: str) -> dict:
    """Download audio from YouTube URL as 16kHz mono WAV. Returns metadata dict."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Get video metadata first
    meta_result = subprocess.run(
        ["yt-dlp", "--dump-json", "--no-playlist", url],
        capture_output=True, text=True, check=True
    )
    meta = json.loads(meta_result.stdout)

    video_id = meta.get("id", "unknown")
    audio_path = output_dir / f"{video_id}.wav"

    if not audio_path.exists():
        subprocess.run([
            "yt-dlp",
            "--extract-audio",
            "--audio-format", "wav",
            "--postprocessor-args", "ffmpeg:-ar 16000 -ac 1",
            "--output", str(audio_path),
            "--no-playlist",
            url
        ], check=True)

    return {
        "audio_path": str(audio_path),
        "video_id": video_id,
        "title": meta.get("title", ""),
        "channel": meta.get("channel", meta.get("uploader", "")),
        "upload_date": meta.get("upload_date", ""),  # YYYYMMDD string
        "duration_seconds": meta.get("duration", 0),
        "url": url,
        "description": meta.get("description", ""),
        "thumbnail": meta.get("thumbnail", ""),
    }

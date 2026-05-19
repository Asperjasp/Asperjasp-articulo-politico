def diarize(audio_path: str, hf_token: str) -> list[dict]:
    """Run speaker diarization with pyannote. Returns list of {start, end, speaker} segments."""
    # Import here to avoid slow startup when diarization is skipped
    from pyannote.audio import Pipeline
    import torch

    print("Loading diarization model (first run downloads ~1GB)...")
    pipeline = Pipeline.from_pretrained(
        "pyannote/speaker-diarization-3.1",
        use_auth_token=hf_token,
    )
    pipeline.to(torch.device("cpu"))

    print("Running diarization (CPU mode, ~15-30 min for 40-min audio)...")
    diarization = pipeline(audio_path)

    segments = []
    for turn, _, speaker in diarization.itertracks(yield_label=True):
        segments.append({
            "start": round(turn.start, 3),
            "end": round(turn.end, 3),
            "speaker": speaker,
        })

    return segments

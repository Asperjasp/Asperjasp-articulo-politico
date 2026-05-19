import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
HF_TOKEN = os.getenv("HF_TOKEN")

WHISPER_API_LIMIT_MB = 25
AUDIO_SAMPLE_RATE = 16000
CHUNK_OVERLAP_SECONDS = 2
TIMESTAMP_HEADING_INTERVAL = 180  # seconds between transcript headings

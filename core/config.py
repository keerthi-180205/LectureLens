"""All settings in one place. Each can be overridden with an environment variable."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("TUTOR_DATA_DIR", BASE_DIR / "data"))

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("TUTOR_EMBED_MODEL", "bge-m3")
ANSWER_MODEL = os.getenv("TUTOR_ANSWER_MODEL", "gemma3:4b")
# Ollama silently cuts off prompts longer than the context window.
# Indian-language captions use many tokens, so the window is set explicitly.
NUM_CTX = int(os.getenv("TUTOR_NUM_CTX", "8192"))
MAX_REPLY_TOKENS = 600

# Transcript chunking, in seconds.
CHUNK_SECONDS = 50
OVERLAP_SECONDS = 10

# Search.
TOP_K = 5
CANDIDATES = 30  # how many results each search method contributes before merging
MAX_PER_VIDEO = 3
# If even the closest chunk is less similar than this, the question is "not in the course".
MIN_SIMILARITY = float(os.getenv("TUTOR_MIN_SIMILARITY", "0.45"))

# Pause between caption downloads so YouTube is less likely to block you.
# With a 2 second pause, YouTube blocked a test import after about 20 videos.
FETCH_DELAY_SECONDS = float(os.getenv("TUTOR_FETCH_DELAY", "10"))

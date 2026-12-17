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

# Who writes answers, lesson outlines and quizzes: "ollama" (local, the default), "gemini" or
# "claude" (both hosted: the key or login is read from the environment, never from this code).
# Search embeddings always come from the local embedding model.
LLM_PROVIDER = os.getenv("TUTOR_LLM_PROVIDER", "ollama").lower()
# "gemini-pro-latest" is Google's alias for its newest Pro model; name an exact model to pin it.
GEMINI_MODEL = os.getenv("TUTOR_GEMINI_MODEL", "gemini-pro-latest")
CLAUDE_MODEL = os.getenv("TUTOR_CLAUDE_MODEL", "claude-opus-5-5")
CLAUDE_EFFORT = os.getenv("TUTOR_CLAUDE_EFFORT", "medium")  # low, medium, high, xhigh or max
# When Claude declines a request, let the API retry it on a fallback model. "0" turns it off.
CLAUDE_FALLBACKS = os.getenv("TUTOR_CLAUDE_FALLBACKS", "1") != "0"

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

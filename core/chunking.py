"""Turn short caption lines into overlapping windows that carry enough context."""

from core import config


def make_chunks(snippets: list[dict], window: float = config.CHUNK_SECONDS,
                overlap: float = config.OVERLAP_SECONDS) -> list[dict]:
    """Group caption snippets into chunks of about `window` seconds.

    Each chunk is {"start", "end", "text"}. Neighbouring chunks share about
    `overlap` seconds, so an explanation is not lost at a boundary.
    """
    if not 0 <= overlap < window:
        raise ValueError("overlap must be at least 0 and smaller than window")

    lines = sorted((s for s in snippets if s["text"].strip()), key=lambda s: s["start"])
    chunks = []
    first = 0
    while first < len(lines):
        start = lines[first]["start"]
        after = first
        while after < len(lines) and lines[after]["start"] < start + window:
            after += 1
        group = lines[first:after]
        chunks.append({
            "start": start,
            "end": max(s["start"] + s["duration"] for s in group),
            "text": " ".join(" ".join(s["text"].split()) for s in group),
        })
        if after == len(lines):
            break
        # The next chunk begins `overlap` seconds before this window closes.
        first += 1
        while first < after and lines[first]["start"] < start + window - overlap:
            first += 1
    return chunks


def format_time(seconds: float) -> str:
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"

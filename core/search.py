"""Find the moments in a course that match a question.

Two searches are combined:
  * meaning  - embedding similarity, which works across languages
  * keywords - BM25, which is good at exact names such as `HashMap`
Their rankings are merged with reciprocal rank fusion.
"""

import math
import re
from collections import Counter

from core import config, ollama, store

# Splitting on separators (rather than matching \w+) keeps Indian-language words whole:
# Python's \w does not include their vowel signs.
_SEPARATORS = re.compile(r"""[\s.,;:!?()\[\]{}<>"'`|/\\=+\-*&^%$#@~।]+""")
_STOPWORDS = frozenset(
    "a an and are as at be by can do does for from how i in is it me my of on or the "
    "this to use used using was we what when where which why with you".split()
)


def tokenize(text: str) -> list[str]:
    return [w for w in _SEPARATORS.split(text.lower()) if w and w not in _STOPWORDS]


def bm25_rank(query: str, documents: list[str], k1: float = 1.5, b: float = 0.75) -> list[int]:
    """Return indexes of documents sharing a word with the query, best first."""
    tokenized = [Counter(tokenize(d)) for d in documents]
    if not tokenized:
        return []
    lengths = [sum(c.values()) for c in tokenized]
    average = sum(lengths) / len(lengths) or 1
    scores = [0.0] * len(documents)
    for term in set(tokenize(query)):
        containing = sum(term in c for c in tokenized)
        if not containing:
            continue
        rarity = math.log(1 + (len(documents) - containing + 0.5) / (containing + 0.5))
        for i, counts in enumerate(tokenized):
            frequency = counts[term]
            if frequency:
                norm = k1 * (1 - b + b * lengths[i] / average)
                scores[i] += rarity * frequency * (k1 + 1) / (frequency + norm)
    return sorted((i for i, s in enumerate(scores) if s > 0), key=lambda i: -scores[i])


def merge_rankings(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Reciprocal rank fusion: items placed high in several rankings come first."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0) + 1 / (k + position)
    return sorted(scores, key=lambda item: -scores[item])


def pick_diverse(chunks: list[dict], top_k: int) -> list[dict]:
    """Drop near-duplicate moments and stop one video from filling every slot."""
    chosen: list[dict] = []
    for chunk in chunks:
        same_video = [c for c in chosen if c["video_id"] == chunk["video_id"]]
        if len(same_video) >= config.MAX_PER_VIDEO:
            continue
        if any(abs(c["start"] - chunk["start"]) < config.CHUNK_SECONDS for c in same_video):
            continue
        chosen.append(chunk)
        if len(chosen) == top_k:
            break
    return chosen


def search(course_id: str, question: str, top_k: int = config.TOP_K,
           mode: str = "hybrid") -> list[dict]:
    """Return up to `top_k` chunks, or [] when the course does not seem to cover the question.

    `mode` is "hybrid" (normal), or "meaning" / "keyword" to compare them in evaluation.
    """
    if mode not in ("hybrid", "meaning", "keyword"):
        raise ValueError(f"unknown search mode: {mode}")

    by_meaning = []
    if mode != "keyword":
        vector = ollama.embed([question])[0]
        by_meaning = store.nearest_chunks(course_id, vector, config.CANDIDATES)
        if not by_meaning or by_meaning[0]["similarity"] < config.MIN_SIMILARITY:
            return []

    by_keyword = []
    if mode != "meaning":
        everything = store.get_chunks(course_id)
        ranked = bm25_rank(question, [f"{c['video_title']} {c['text']}" for c in everything])
        by_keyword = [everything[i] for i in ranked[:config.CANDIDATES]]

    found = {c["id"]: c for c in by_keyword}
    found.update({c["id"]: c for c in by_meaning})  # keeps the similarity value
    order = merge_rankings([[c["id"] for c in by_meaning], [c["id"] for c in by_keyword]])
    return pick_diverse([found[i] for i in order], top_k)

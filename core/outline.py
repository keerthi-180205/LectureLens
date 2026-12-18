"""The ideas a lesson teaches, so a quiz can cover the whole lesson and not one moment.

The captions of a whole lesson are far longer than the model can read at once, so the lesson
is read in groups of a few chunks (about two minutes each). The ideas of every group are
listed, repeats are removed, and the list is kept on disk so it is made only once.
"""

import json
import math
import re

from core import config, llm, ollama

VERSION = 2  # change this to throw away saved outlines when the instructions change
DUPLICATE = 0.85  # two ideas this similar in meaning are the same one (questions: SAME_QUESTION)
GROUP = 3  # chunks read together
OUTLINE_MAX_TOKENS = 250

SYSTEM = """You read the automatic caption of one part of a programming lecture. It may not be \
in English and may contain mistakes.
List up to 3 programming ideas that the speaker really teaches in it.
Rules:
- Each idea is one short English sentence that makes sense on its own: a rule, a definition \
or a technique.
- Never mention the speaker, the lesson, the video or "the code".
- Only list ideas about the main topic of the lesson, which its title names. Skip side \
remarks, jokes and recaps of earlier lessons.
- Return an empty list for greetings, announcements, exercise instructions, or when nothing \
is actually taught."""

SCHEMA = {
    "type": "object",
    "properties": {"concepts": {"type": "array", "items": {"type": "string"}, "maxItems": 3}},
    "required": ["concepts"],
}


def similar(a: str, b: str, limit: float = 0.6) -> bool:
    """True when two texts share most of their words (a cheap test for repeats)."""
    first, second = set(re.findall(r"\w+", a.lower())), set(re.findall(r"\w+", b.lower()))
    return bool(first and second) and len(first & second) / len(first | second) >= limit


def cosine(a: list[float], b: list[float]) -> float:
    """How alike two embeddings are in meaning: 1 is the same, 0 is unrelated."""
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def groups(chunks: list[dict]) -> list[list[dict]]:
    return [chunks[i:i + GROUP] for i in range(0, len(chunks), GROUP)]


def ideas_in(title: str, group: list[dict]) -> list[str]:
    """The ideas one group of chunks teaches (none if the model gives no usable list)."""
    text = "\n".join(c["text"] for c in group)
    try:
        reply = llm.generate(f"Lesson: {title}\n\nCAPTION:\n{text}", SYSTEM, schema=SCHEMA,
                             temperature=0.2, max_tokens=OUTLINE_MAX_TOKENS)
        found = json.loads(reply)["concepts"]
    except (ollama.BadReply, json.JSONDecodeError, KeyError, TypeError):
        return []
    cleaned = [i.strip() for i in found if isinstance(i, str)]
    return [i for i in cleaned if 8 <= len(i) <= 200][:3]


def build(chunks: list[dict]) -> list[dict]:
    """Every distinct idea of the lesson, in order, with the stretch of video it came from."""
    kept = []
    for group in groups(chunks):
        for idea in ideas_in(chunks[0]["video_title"], group):
            if any(similar(idea, k["idea"]) for k in kept):
                continue
            kept.append({"idea": idea, "start": int(group[0]["start"]),
                         "last": int(group[-1]["start"]), "end": int(group[-1]["end"])})
    return without_repeats(kept)


def without_repeats(items: list[dict]) -> list[dict]:
    """Drop an idea that means the same as an earlier one (reworded ideas share few words)."""
    if len(items) < 2:
        return items
    vectors = ollama.embed([item["idea"] for item in items])
    kept, kept_vectors = [], []
    for item, vector in zip(items, vectors):
        if any(cosine(vector, other) >= DUPLICATE for other in kept_vectors):
            continue
        kept.append(item)
        kept_vectors.append(vector)
    return kept


def _path(course_id: str, video_id: str):
    safe = r"[A-Za-z0-9_-]+"
    if re.fullmatch(safe, course_id) and re.fullmatch(safe, video_id):
        # Each model keeps its own outline: ideas written by another model are not reused.
        model = re.sub(r"[^A-Za-z0-9]+", "-", llm.model_name())
        return config.DATA_DIR / "outlines" / f"{course_id}_{video_id}_{model}.json"
    return None


def get(course_id: str, video_id: str, chunks: list[dict]) -> list[dict]:
    """The lesson's ideas: from disk if already made, otherwise built now (this takes a while).

    An empty list means no ideas could be found. That is not saved, so the next quiz tries again.
    """
    path = _path(course_id, video_id)
    if path and path.exists():
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["version"] == VERSION and saved["chunks"] == len(chunks):
                return saved["ideas"]
        except (json.JSONDecodeError, KeyError, OSError):
            pass  # unreadable or old: make it again

    ideas = build(chunks)
    if ideas and path:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"version": VERSION, "chunks": len(chunks),
                                         "ideas": ideas}, ensure_ascii=False, indent=1),
                             encoding="utf-8")
        temporary.replace(path)
    return ideas


def source(idea: dict, chunks: list[dict]) -> dict:
    """What the quiz writer reads for one idea: the captions of the stretch it came from."""
    covered = [c for c in chunks if idea["start"] <= c["start"] <= idea["last"]]
    first = chunks[0]
    return {
        "video_id": first["video_id"], "video_title": first["video_title"],
        "video_number": first["video_number"], "start": idea["start"], "end": idea["end"],
        "text": " ".join(c["text"] for c in covered), "idea": idea["idea"],
    }

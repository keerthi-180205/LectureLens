"""Saved data: course descriptions (JSON files) and searchable chunks (ChromaDB)."""

import json
import re
from functools import lru_cache

import chromadb
from chromadb.config import Settings

from core import config


@lru_cache(maxsize=1)
def _client(path: str):
    return chromadb.PersistentClient(path=path, settings=Settings(anonymized_telemetry=False))


def _collection():
    # Vectors from different embedding models cannot be mixed, so each model gets its own set.
    model = re.sub(r"[^A-Za-z0-9_-]", "-", config.EMBED_MODEL)
    return _client(str(config.DATA_DIR / "chroma")).get_or_create_collection(
        f"chunks-{model}", metadata={"hnsw:space": "cosine"}, embedding_function=None
    )


def _where(course_id: str, video_id: str | None = None) -> dict:
    if video_id is None:
        return {"course_id": course_id}
    return {"$and": [{"course_id": course_id}, {"video_id": video_id}]}


# ---------------- chunks ----------------

def save_chunks(course_id: str, video: dict, chunks: list[dict], vectors: list[list[float]]):
    """Replace everything stored for one video."""
    collection = _collection()
    collection.delete(where=_where(course_id, video["id"]))
    collection.add(
        ids=[f"{course_id}:{video['id']}:{i}" for i in range(len(chunks))],
        embeddings=vectors,
        documents=[c["text"] for c in chunks],
        metadatas=[{
            "course_id": course_id,
            "video_id": video["id"],
            "video_title": video["title"],
            "video_number": video["number"],
            "start": float(c["start"]),
            "end": float(c["end"]),
        } for c in chunks],
    )


def has_video(course_id: str, video_id: str) -> bool:
    return bool(_collection().get(where=_where(course_id, video_id), limit=1)["ids"])


def get_chunks(course_id: str, video_id: str | None = None) -> list[dict]:
    result = _collection().get(
        where=_where(course_id, video_id), include=["documents", "metadatas"]
    )
    chunks = [
        {"id": i, "text": text, **meta}
        for i, text, meta in zip(result["ids"], result["documents"], result["metadatas"])
    ]
    return sorted(chunks, key=lambda c: (c["video_number"], c["start"]))


def nearest_chunks(course_id: str, vector: list[float], limit: int) -> list[dict]:
    """Closest chunks by meaning, best first, each with a cosine `similarity`."""
    result = _collection().query(
        query_embeddings=[vector], n_results=limit, where=_where(course_id),
        include=["documents", "metadatas", "distances"],
    )
    return [
        {"id": i, "text": text, "similarity": 1 - distance, **meta}
        for i, text, meta, distance in zip(
            result["ids"][0], result["documents"][0],
            result["metadatas"][0], result["distances"][0],
        )
    ]


# ---------------- courses ----------------

def save_course(course: dict):
    path = config.DATA_DIR / "courses" / f"{course['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(course, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def get_course(course_id: str) -> dict | None:
    # The ID becomes part of a file path, so reject anything unexpected.
    if not re.fullmatch(r"[A-Za-z0-9_-]+", course_id):
        return None
    path = config.DATA_DIR / "courses" / f"{course_id}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def list_courses() -> list[dict]:
    folder = config.DATA_DIR / "courses"
    courses = [json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")]
    return sorted(courses, key=lambda c: c["title"].lower())

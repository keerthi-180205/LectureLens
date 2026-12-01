"""Tests run offline: Ollama and YouTube are replaced, and data goes to a temporary folder."""

import hashlib

import pytest

from core import config, ollama, search, store

DIMENSIONS = 64


def fake_embed(texts, batch_size=16):
    """A stand-in embedding: texts sharing words get similar vectors."""
    vectors = []
    for text in texts:
        vector = [0.0] * DIMENSIONS
        vector[0] = 0.01  # never all zeros
        for word in search.tokenize(text):
            vector[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIMENSIONS] += 1
        vectors.append(vector)
    return vectors


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "FETCH_DELAY_SECONDS", 0)
    monkeypatch.setattr(config, "MIN_SIMILARITY", 0.2)
    monkeypatch.setattr(ollama, "embed", fake_embed)

    def no_model(*args, **kwargs):
        raise AssertionError("a test tried to call the real model")

    monkeypatch.setattr(ollama, "generate", no_model)


def lesson(video_id, number, title, texts):
    video = {"id": video_id, "title": title, "number": number, "status": "indexed"}
    chunks = [{"start": i * 60.0, "end": i * 60.0 + 50, "text": t} for i, t in enumerate(texts)]
    return video, chunks


@pytest.fixture
def course():
    """A small imported course with two lessons."""
    lessons = [
        lesson("vidloops", 1, "Loops", [
            "welcome to the channel",
            "a for loop repeats a block of code",
            "a while loop checks the condition first",
            "do while runs the body at least once",
            "break leaves the loop early",
        ]),
        lesson("vidmethod", 2, "Method Overloading", [
            "overloading means methods share a name",
            "overloaded methods differ in parameters",
        ]),
    ]
    data = {"id": "PLtestcourse123", "title": "Test Course", "videos": [v for v, _ in lessons]}
    store.save_course(data)
    for video, chunks in lessons:
        texts = [f"{video['title']}\n{c['text']}" for c in chunks]
        store.save_chunks(data["id"], video, chunks, fake_embed(texts))
    return data

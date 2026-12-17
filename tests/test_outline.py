import itertools
import json
import random

import pytest
from fastapi.testclient import TestClient

from api.main import app
from core import config, ollama, outline, progress, quiz, store

client = TestClient(app)

IDEAS = [
    "A for loop repeats a block of code a set number of times",
    "A while loop checks its condition before every pass",
    "A do while loop always runs its body at least once",
    "The break statement leaves a loop early",
]


def question_reply(text):
    return json.dumps({"usable": True, "question": text,
                       "options": ["do while", "while", "for", "none"], "answer_index": 0,
                       "explanation": "The condition is checked afterwards."})


def blind_answer(prompt):
    right = next(line for line in prompt.splitlines() if line.endswith(". do while"))
    return json.dumps({"answer_index": int(right.split(".")[0])})


def idea_model(monkeypatch):
    """A model that lists two ideas per group of captions and writes one question per idea."""
    seen = {"outline": 0, "writer": []}

    def generate(prompt, system, **options):
        if system == quiz.CHECK_SYSTEM:
            return blind_answer(prompt)
        if system == outline.SYSTEM:
            n = seen["outline"]
            seen["outline"] += 1
            return json.dumps({"concepts": [IDEAS[(2 * n) % 4], IDEAS[(2 * n + 1) % 4]]})
        seen["writer"].append(prompt)
        idea = prompt.split("TEST THIS IDEA: ")[-1]
        return question_reply(f"Which statement is correct about this: {idea}?")

    monkeypatch.setattr(ollama, "generate", generate)
    return seen


def test_similar_texts_share_most_words():
    assert outline.similar("Which loop runs at least once?",
                           "Which loop always runs at least once?")
    assert not outline.similar("What does break do?", "Which loop checks first?")


def test_outline_lists_distinct_ideas_and_is_kept(course, monkeypatch):
    seen = idea_model(monkeypatch)
    chunks = store.get_chunks(course["id"], "vidloops")  # 5 chunks: groups of 3 and 2

    first = outline.get(course["id"], "vidloops", chunks)
    assert [i["idea"] for i in first] == IDEAS
    assert [i["start"] for i in first] == [0, 0, 180, 180]
    assert seen["outline"] == 2

    assert outline.get(course["id"], "vidloops", chunks) == first
    assert seen["outline"] == 2  # read from disk, no new model calls


def test_repeated_ideas_are_listed_once(course, monkeypatch):
    def generate(prompt, system, **options):
        return json.dumps({"concepts": [IDEAS[0], "A for loop repeats a block of code often"]})

    monkeypatch.setattr(ollama, "generate", generate)
    chunks = store.get_chunks(course["id"], "vidloops")
    assert [i["idea"] for i in outline.get(course["id"], "vidloops", chunks)] == [IDEAS[0]]


def test_nothing_is_saved_when_no_ideas_are_found(course, monkeypatch):
    monkeypatch.setattr(ollama, "generate", lambda *a, **k: "garbage")
    chunks = store.get_chunks(course["id"], "vidloops")
    assert outline.get(course["id"], "vidloops", chunks) == []
    assert not (config.DATA_DIR / "outlines").exists()


def test_quiz_asks_about_ideas_from_across_the_lesson(course, monkeypatch):
    seen = idea_model(monkeypatch)
    made = quiz.create(course["id"], "vidloops", count=2, rng=random.Random(1))
    stored = progress.get_quiz(made["id"])

    assert len(stored["questions"]) == 2
    assert all("TEST THIS IDEA" in prompt for prompt in seen["writer"])
    assert {q["at"] for q in stored["questions"]} == {0, 180}  # one idea from each group
    assert len({q["idea"] for q in stored["questions"]}) == 2
    # the student is sent to the lesson, with the idea in words, not to one moment
    for q in stored["questions"]:
        assert q["moment"]["idea"] == q["idea"] and q["moment"]["start"] == 0
        assert q["moment"]["video_id"] == "vidloops"


def test_near_duplicate_questions_are_not_asked_twice(course, monkeypatch):
    texts = itertools.cycle(["Which loop always runs its body at least once?",
                             "Which loop runs its body at least once?"])

    def generate(prompt, system, **options):
        if system == quiz.CHECK_SYSTEM:
            return blind_answer(prompt)
        return question_reply(next(texts))

    monkeypatch.setattr(ollama, "generate", generate)
    made = quiz.create(course["id"], "vidloops", count=3)
    assert len(made["questions"]) == 1


def test_topic_quiz_draws_questions_from_the_lessons_that_teach_it(course, monkeypatch):
    seen = idea_model(monkeypatch)
    made = quiz.create(course["id"], topic="while loop checks the condition", count=2)
    stored = progress.get_quiz(made["id"])

    assert len(stored["questions"]) >= 1
    assert all(q["idea"] in IDEAS for q in stored["questions"])
    assert all("TEST THIS IDEA" in prompt for prompt in seen["writer"])
    assert "while" in seen["writer"][0].lower()  # the best-matching idea was asked first


def test_topic_that_the_course_does_not_cover_is_refused(course, monkeypatch):
    idea_model(monkeypatch)
    with pytest.raises(quiz.QuizError, match="not seem to be covered"):
        quiz.create(course["id"], topic="photosynthesis chlorophyll sunlight")


def test_a_quiz_needs_a_lesson_or_a_topic_but_not_both(course, monkeypatch):
    idea_model(monkeypatch)
    for body in ({}, {"video_id": "vidloops", "topic": "loops"}, {"topic": "   "}):
        response = client.post("/quiz", json={"course_id": course["id"], **body})
        assert response.status_code == 422


def test_topic_quiz_through_the_api(course, monkeypatch):
    idea_model(monkeypatch)
    response = client.post("/quiz", json={"course_id": course["id"], "count": 1,
                                          "topic": "do while loop runs the body"})
    assert response.status_code == 200
    assert "answer_index" not in json.dumps(response.json())


def test_progress_follows_ideas_and_review_points_to_the_lesson(course, monkeypatch):
    idea_model(monkeypatch)
    made = quiz.create(course["id"], "vidloops", count=2, rng=random.Random(1))
    wrong = [(q["answer_index"] + 1) % 4 for q in progress.get_quiz(made["id"])["questions"]]
    marked = quiz.submit(made["id"], wrong)
    assert all(r["moment"]["idea"] for r in marked["results"])

    [lesson] = progress.report(course["id"])
    assert lesson["weak"] and len(lesson["revise"]) == 2  # two ideas, same lesson start
    assert progress.missed_keys(course["id"], "vidloops") == {m["idea"] for m in lesson["revise"]}
    assert progress.missed_keys(course["id"], "vidmethod") == set()


def test_topic_quiz_uses_only_the_lesson_that_teaches_the_topic(course, monkeypatch):
    idea_model(monkeypatch)
    made = quiz.create(course["id"], topic="overloading methods share a name", count=2)
    stored = progress.get_quiz(made["id"])

    assert {q["moment"]["video_id"] for q in stored["questions"]} == {"vidmethod"}
    assert made["lessons"] == [{"video_number": 2, "video_title": "Method Overloading"}]


def test_an_idea_with_the_same_meaning_in_other_words_is_dropped(course, monkeypatch):
    concepts = ["A for loop repeats code", "Iteration with loops runs blocks again",
                "The break statement leaves early"]
    monkeypatch.setattr(ollama, "generate",
                        lambda *a, **k: json.dumps({"concepts": concepts}))
    # the same direction for anything about loops, another one for the rest
    monkeypatch.setattr(ollama, "embed", lambda texts, **k: [
        [1.0, 0.0] if "loop" in t.lower() else [0.0, 1.0] for t in texts])

    chunks = store.get_chunks(course["id"], "vidloops")
    assert [i["idea"] for i in outline.build(chunks)] == [concepts[0], concepts[2]]


def test_a_question_that_repeats_another_in_other_words_is_dropped(course, monkeypatch):
    texts = itertools.cycle(["Which loop runs its body at least once?",
                             "What construct guarantees one pass through a loop first?"])

    def generate(prompt, system, **options):
        if system == quiz.CHECK_SYSTEM:
            return blind_answer(prompt)
        return question_reply(next(texts))

    monkeypatch.setattr(ollama, "generate", generate)
    monkeypatch.setattr(ollama, "embed", lambda texts, **k: [[1.0, 0.0] for _ in texts])
    made = quiz.create(course["id"], "vidloops", count=3)
    assert len(made["questions"]) == 1

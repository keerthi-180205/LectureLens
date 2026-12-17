import json
import random
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api.main import app
from core import ollama, progress, quiz

client = TestClient(app)
REAL_GENERATE = ollama.generate  # kept before the test setup replaces it


def reply(question="Which loop runs at least once?", **changes):
    data = {"usable": True, "question": question, "options": ["do while", "while", "for", "none"],
            "answer_index": 0, "explanation": "The condition is checked afterwards."}
    return json.dumps({**data, **changes})


@pytest.fixture
def writer(monkeypatch):
    """A fake model that writes a new question every call."""
    calls = []

    def generate(prompt, system, **options):
        if system == quiz.CHECK_SYSTEM:  # the fake model knows the right option
            right = next(line for line in prompt.splitlines() if line.endswith(". do while"))
            return json.dumps({"answer_index": int(right.split(".")[0])})
        calls.append(prompt)
        return reply(question=f"Question {len(calls)}?")

    monkeypatch.setattr(ollama, "generate", generate)
    return calls


@pytest.mark.parametrize("bad", [
    "not json",
    "[]",
    reply(usable=False),
    reply(options=["a", "b", "c"]),
    reply(options=["a", "A", "b", "c"]),
    reply(options=["a", "", "b", "c"]),
    reply(answer_index=4),
    reply(answer_index="0"),
    reply(question="  "),
    reply(question="What does the code snippet print?"),
    reply(question="What is the purpose of the loop in the provided exercise?"),
    reply(question="What does the speaker say about loops?"),
    reply(question="What is the primary purpose of the Scanner class in this program?"),
    reply(question="To get a name, the code first uses Scanner. What is its purpose?"),
    reply(options=["A. do while", "B. while", "C. for", "D. none"]),
    reply(options=["do while", "while", "for", "B A switch runs one block"]),
    reply(question="What is the initial task suggested in the tutorial?"),
    reply(question="What is the purpose of a variable named 'deposit' in the described program?"),
    reply(explanation="Option 2 is right because the condition is checked afterwards."),
    reply(explanation="The answer is (b) because the body runs once."),
])
def test_unsound_questions_are_rejected(bad):
    assert quiz.parse_question(bad) is None


def test_sound_questions_are_kept():
    assert quiz.parse_question(reply())["question"] == "Which loop runs at least once?"
    plain = reply(question="Which statement skips to the next pass of a loop?",
                  explanation="Continue jumps to the next pass, unlike break which leaves.")
    assert quiz.parse_question(plain) is not None


def test_a_complete_question_can_be_accepted_even_if_marked_unusable(monkeypatch):
    assert quiz.parse_question(reply(usable=False)) is None
    monkeypatch.setattr(quiz, "TRUST_USABLE", False)
    assert quiz.parse_question(reply(usable=False)) is not None
    # the other checks still apply
    assert quiz.parse_question(reply(usable=False, options=["a", "b", "c"])) is None


def test_shuffle_keeps_the_right_answer():
    item = quiz.parse_question(reply())
    for seed in range(20):
        mixed = quiz.shuffle_options(item, random.Random(seed))
        assert mixed["options"][mixed["answer_index"]] == "do while"


def test_missed_moments_are_asked_again_first():
    chunks = [{"start": s * 60} for s in range(8)]
    order = quiz.candidate_order(chunks, 3, {420}, random.Random(1))
    assert order[0]["start"] == 420
    assert chunks[0] not in order  # greeting skipped


def test_quiz_flow_hides_answers_and_tracks_weak_topics(course, writer):
    made = client.post("/quiz", json={"course_id": course["id"], "video_id": "vidloops"}).json()
    assert len(made["questions"]) == 3
    assert "answer_index" not in json.dumps(made)

    stored = progress.get_quiz(made["id"])
    right = [q["answer_index"] for q in stored["questions"]]
    answers = [right[0], (right[1] + 1) % 4, (right[2] + 1) % 4]
    marked = client.post(f"/quiz/{made['id']}/submit", json={"answers": answers}).json()
    assert marked["score"] == 1

    report = client.get(f"/progress/{course['id']}").json()
    assert report[0]["weak"] and len(report[0]["revise"]) == 2

    again = client.post(f"/quiz/{made['id']}/submit", json={"answers": right})
    assert again.status_code == 400 and "already" in again.json()["detail"]


def test_answering_correctly_later_clears_the_weak_topic(course, writer):
    for chosen_offset in (1, 0):  # first all wrong, then all right
        made = quiz.create(course["id"], "vidmethod", count=2)
        stored = progress.get_quiz(made["id"])
        quiz.submit(made["id"], [(q["answer_index"] + chosen_offset) % 4
                                 for q in stored["questions"]])
    [lesson] = progress.report(course["id"])
    assert not lesson["weak"] and lesson["revise"] == []


def test_summary_counts_only_submitted_quizzes_of_this_course(course, writer):
    empty = {"quizzes": 0, "answered": 0, "correct": 0, "weak": 0}
    url = f"/progress/{course['id']}/summary"
    assert client.get(url).json() == empty

    quiz.create(course["id"], "vidloops", count=2)  # never submitted
    made = quiz.create(course["id"], "vidmethod", count=2)
    right = [q["answer_index"] for q in progress.get_quiz(made["id"])["questions"]]
    quiz.submit(made["id"], right)

    assert client.get(url).json() == {"quizzes": 1, "answered": 2, "correct": 2, "weak": 0}
    assert progress.summary("PLanothercourse") == empty
    assert client.get("/progress/PLmissing/summary").status_code == 404


def test_question_is_dropped_when_the_second_check_disagrees(course, monkeypatch):
    def generate(prompt, system, **options):
        if system == quiz.CHECK_SYSTEM:
            wrong = next(line for line in prompt.splitlines() if line.endswith(". none"))
            return json.dumps({"answer_index": int(wrong.split(".")[0])})
        return reply()

    monkeypatch.setattr(ollama, "generate", generate)
    with pytest.raises(quiz.QuizError):
        quiz.create(course["id"], "vidloops")


def test_model_call_is_retried_once_when_the_model_process_dies(monkeypatch):
    died = {"error": "model runner has unexpectedly stopped"}
    replies = []

    def post(url, json, timeout):
        body = replies.pop(0)
        return SimpleNamespace(status_code=500 if "error" in body else 200, json=lambda: body)

    monkeypatch.setattr(ollama, "RETRY_DELAY_SECONDS", 0)
    monkeypatch.setattr(ollama.requests, "post", post)

    replies[:] = [died, {"response": "ok"}]
    assert REAL_GENERATE("q", "s") == "ok"

    replies[:] = [died, died]
    with pytest.raises(ollama.OllamaError, match="smaller model"):
        REAL_GENERATE("q", "s")
    assert replies == []


@pytest.mark.parametrize("stuck_on", ["writing", "checking"])
def test_one_stuck_reply_does_not_lose_the_quiz(course, writer, monkeypatch, stuck_on):
    working = ollama.generate
    stuck = []

    def generate(prompt, system, **options):
        step = "checking" if system == quiz.CHECK_SYSTEM else "writing"
        if step == stuck_on and not stuck:
            stuck.append(prompt)
            raise ollama.BadReply("stuck")
        return working(prompt, system, **options)

    monkeypatch.setattr(ollama, "generate", generate)
    made = quiz.create(course["id"], "vidloops", count=3)
    assert stuck and len(made["questions"]) == 3


def test_quiz_that_is_always_stuck_reports_a_clear_error(course, monkeypatch):
    def generate(prompt, system, **options):
        raise ollama.BadReply("stuck")

    monkeypatch.setattr(ollama, "generate", generate)
    response = client.post("/quiz", json={"course_id": course["id"], "video_id": "vidloops"})
    assert response.status_code == 422
    assert "try again" in response.json()["detail"]


def test_quiz_still_stops_when_the_model_cannot_be_used(course, monkeypatch):
    def generate(prompt, system, **options):
        raise ollama.OllamaError("Ollama is not running.")

    monkeypatch.setattr(ollama, "generate", generate)
    response = client.post("/quiz", json={"course_id": course["id"], "video_id": "vidloops"})
    assert response.status_code == 503


def fake_ollama(monkeypatch, status, body):
    """Replace the network call and return the list of requests that were sent."""
    sent = []

    def post(url, json, timeout):
        sent.append(json)
        return SimpleNamespace(status_code=status, json=lambda: body)

    monkeypatch.setattr(ollama.requests, "post", post)
    return sent


@pytest.mark.parametrize("status, body", [
    (500, {"error": "prediction aborted, token repeat limit reached"}),
    (200, {"response": "  \n "}),
])
def test_failed_reply_is_reported_as_bad_reply(monkeypatch, status, body):
    sent = fake_ollama(monkeypatch, status, body)
    with pytest.raises(ollama.BadReply):
        REAL_GENERATE("q", "s")
    assert len(sent) == 1


def test_reply_limits_are_sent_to_the_model(monkeypatch):
    sent = fake_ollama(monkeypatch, 200, {"response": "ok"})
    REAL_GENERATE("q", "s")
    REAL_GENERATE("q", "s", max_tokens=quiz.CHECK_MAX_TOKENS)
    assert [r["options"]["num_predict"] for r in sent] == [600, 40]


def test_wrong_number_of_answers(course, writer):
    made = quiz.create(course["id"], "vidmethod", count=2)
    response = client.post(f"/quiz/{made['id']}/submit", json={"answers": [0]})
    assert response.status_code == 400


def test_quiz_errors(course, monkeypatch):
    missing = client.post("/quiz", json={"course_id": course["id"], "video_id": "nope"})
    assert missing.status_code == 422
    monkeypatch.setattr(ollama, "generate", lambda *a, **k: "garbage")
    useless = client.post("/quiz", json={"course_id": course["id"], "video_id": "vidloops"})
    assert useless.status_code == 422


def test_api_validates_input(course):
    def ask(**body):
        return client.post("/ask", json=body).status_code

    assert ask(course_id=course["id"], question="   ") == 422
    assert ask(course_id=course["id"], question="x" * 501) == 422
    assert ask(course_id="PLmissing", question="loops") == 404
    bad = client.post("/courses/import", json={"url": "https://example.com"})
    assert bad.status_code == 400


def test_api_reports_model_problems(course, monkeypatch):
    def broken(prompt, system):
        raise ollama.OllamaError("Ollama is not running.")

    monkeypatch.setattr(ollama, "generate", broken)
    response = client.post("/ask", json={"course_id": course["id"], "question": "while loop"})
    assert response.status_code == 503
    assert response.json()["detail"] == "Ollama is not running."


def test_courses_are_listed(course):
    assert [c["id"] for c in client.get("/courses").json()] == [course["id"]]

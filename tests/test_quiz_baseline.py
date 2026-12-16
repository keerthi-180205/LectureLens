import json

from core import ollama, quiz
from evaluation import quiz_baseline


def fake_model(monkeypatch):
    """A model that writes a new, sound question every time it is asked."""
    calls = []

    def generate(prompt, system, **options):
        if system == quiz.CHECK_SYSTEM:
            right = next(line for line in prompt.splitlines() if line.endswith(". do while"))
            return json.dumps({"answer_index": int(right.split(".")[0])})
        calls.append(prompt)
        return json.dumps({
            "usable": True, "question": f"Question number {len(calls)}?",
            "options": ["do while", "while", "for", "none"], "answer_index": 0,
            "explanation": "The condition is checked afterwards.",
        })

    monkeypatch.setattr(ollama, "generate", generate)


def test_baseline_counts_what_passes(course, monkeypatch, capsys, tmp_path):
    fake_model(monkeypatch)
    out = tmp_path / "before.json"
    quiz_baseline.main(["--course", course["id"], "--last", "2", "--out", str(out)])

    printed = capsys.readouterr().out
    assert "Total:" in printed and "repeated" in printed
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert [r["lesson"] for r in saved["results"]] == [1, 2]
    assert all(r["passed"] == r["attempts"] and r["repeats"] == 0 for r in saved["results"])


def test_repeated_questions_are_counted(course, monkeypatch):
    def same_question(prompt, system, **options):
        if system == quiz.CHECK_SYSTEM:
            right = next(line for line in prompt.splitlines() if line.endswith(". do while"))
            return json.dumps({"answer_index": int(right.split(".")[0])})
        return json.dumps({
            "usable": True, "question": "Which loop runs at least once?",
            "options": ["do while", "while", "for", "none"], "answer_index": 0,
            "explanation": "x",
        })

    monkeypatch.setattr(ollama, "generate", same_question)
    video = {"id": "vidloops", "number": 1, "title": "Loops"}
    result = quiz_baseline.measure(course["id"], video, count=3, seed=1)
    assert result["passed"] > 1 and result["repeats"] == result["passed"] - 1

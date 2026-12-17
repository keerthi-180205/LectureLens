import json

from core import ollama, quiz
from evaluation import quiz_baseline


def sound_reply(question):
    return json.dumps({
        "usable": True, "question": question,
        "options": ["do while", "while", "for", "none"], "answer_index": 0,
        "explanation": "The condition is checked afterwards.",
    })


def fake_model(monkeypatch, question=None):
    """A model that writes a sound question every time (a new one unless `question` is set)."""
    calls = []

    def generate(prompt, system, **options):
        if system == quiz.CHECK_SYSTEM:
            right = next(line for line in prompt.splitlines() if line.endswith(". do while"))
            return json.dumps({"answer_index": int(right.split(".")[0])})
        calls.append(prompt)
        return sound_reply(question or f"Question number {len(calls)}?")

    monkeypatch.setattr(ollama, "generate", generate)


def test_baseline_counts_what_passes(course, monkeypatch, capsys, tmp_path):
    fake_model(monkeypatch)
    out = tmp_path / "before.json"
    quiz_baseline.main(["--course", course["id"], "--last", "2", "--runs", "2",
                        "--out", str(out)])

    printed = capsys.readouterr().out
    assert "Total:" in printed and "0 of" in printed  # the audit finds no flaws
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert [run["seed"] for run in saved["runs"]] == [1, 2]
    for run in saved["runs"]:
        assert [r["lesson"] for r in run["results"]] == [1, 2]
        assert all(r["passed"] == r["attempts"] and r["repeats"] == 0 for r in run["results"])


def test_repeated_questions_are_counted(course, monkeypatch):
    fake_model(monkeypatch, question="Which loop runs at least once?")
    video = {"id": "vidloops", "number": 1, "title": "Loops"}
    result = quiz_baseline.measure(course["id"], video, count=3, seed=1)
    assert result["passed"] > 1 and result["repeats"] == result["passed"] - 1


def test_lessons_can_be_spread_across_the_course():
    ready = [{"number": n} for n in range(1, 20)]
    pick = quiz_baseline.choose_lessons
    assert [v["number"] for v in pick(ready, last=4, spread=None)] == [16, 17, 18, 19]
    assert [v["number"] for v in pick(ready, last=4, spread=4)] == [1, 7, 13, 19]
    assert len(pick(ready, last=4, spread=50)) == 19


def test_audit_finds_questions_a_student_should_not_see(tmp_path, capsys):
    saved = {"results": [{"questions": [
        {"question": "What is the purpose of the `if` statement in the provided code snippet?",
         "explanation": "It checks the limit."},
        {"question": "Which method adds values to an array?",
         "explanation": "Option 2 is correct."},
        {"question": "Which loop runs at least once?", "explanation": "do while checks last."},
    ]}]}
    path = tmp_path / "old.json"
    path.write_text(json.dumps(saved), encoding="utf-8")

    assert quiz_baseline.audit(str(path)) == {"questions": 3, "flawed": 2}
    assert "cannot see" in capsys.readouterr().out

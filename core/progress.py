"""Quiz results, kept in SQLite. The app assumes one student per installation."""

import json
import sqlite3
from contextlib import contextmanager

from core import config

WEAK_BELOW = 0.7  # a lesson is "weak" when fewer than 70% of its latest answers are right

_SCHEMA = """
CREATE TABLE IF NOT EXISTS quizzes (
    id TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    submitted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id TEXT NOT NULL,
    video_id TEXT NOT NULL,
    start INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    moment TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def _database():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(config.DATA_DIR / "progress.db", timeout=10)
    try:
        connection.executescript(_SCHEMA)
        with connection:  # commits on success, rolls back on error
            yield connection
    finally:
        connection.close()


def save_quiz(quiz: dict):
    with _database() as db:
        db.execute("INSERT INTO quizzes (id, data) VALUES (?, ?)", (quiz["id"], json.dumps(quiz)))


def get_quiz(quiz_id: str) -> dict | None:
    with _database() as db:
        row = db.execute("SELECT data, submitted FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    return {**json.loads(row[0]), "submitted": bool(row[1])} if row else None


def record_results(quiz: dict, correct: list[bool]) -> bool:
    """Save one submission. Returns False if the quiz had already been submitted."""
    with _database() as db:
        changed = db.execute(
            "UPDATE quizzes SET submitted = 1 WHERE id = ? AND submitted = 0", (quiz["id"],)
        ).rowcount
        if not changed:
            return False
        db.executemany(
            "INSERT INTO attempts (course_id, video_id, start, correct, moment) "
            "VALUES (?, ?, ?, ?, ?)",
            [(quiz["course_id"], q["moment"]["video_id"], q["moment"]["start"], int(ok),
              json.dumps(q["moment"])) for q, ok in zip(quiz["questions"], correct)],
        )
    return True


def _latest(course_id: str) -> list[tuple[str, int, bool, dict]]:
    """The newest result for every moment the student has been asked about."""
    with _database() as db:
        rows = db.execute(
            "SELECT video_id, start, correct, moment FROM attempts WHERE id IN "
            "(SELECT MAX(id) FROM attempts WHERE course_id = ? GROUP BY video_id, start)",
            (course_id,),
        ).fetchall()
    return [(video, start, bool(ok), json.loads(moment)) for video, start, ok, moment in rows]


def missed_starts(course_id: str, video_id: str) -> set[int]:
    return {start for video, start, ok, _ in _latest(course_id) if video == video_id and not ok}


def summary(course_id: str) -> dict:
    """Totals for the progress panel. Answers count once per moment (the newest one)."""
    with _database() as db:
        quizzes = db.execute(
            "SELECT COUNT(*) FROM quizzes "
            "WHERE submitted = 1 AND json_extract(data, '$.course_id') = ?",
            (course_id,),
        ).fetchone()[0]
    lessons = report(course_id)
    return {
        "quizzes": quizzes,
        "answered": sum(x["answered"] for x in lessons),
        "correct": sum(x["correct"] for x in lessons),
        "weak": sum(x["weak"] for x in lessons),
    }


def report(course_id: str) -> list[dict]:
    """Per-lesson scores, weakest first, with the moments to watch again."""
    lessons: dict[str, dict] = {}
    for video_id, _, ok, moment in _latest(course_id):
        lesson = lessons.setdefault(video_id, {
            "video_id": video_id,
            "video_title": moment["video_title"],
            "video_number": moment["video_number"],
            "answered": 0,
            "correct": 0,
            "revise": [],
        })
        lesson["answered"] += 1
        lesson["correct"] += ok
        if not ok:
            lesson["revise"].append(moment)
    for lesson in lessons.values():
        lesson["score"] = lesson["correct"] / lesson["answered"]
        lesson["weak"] = lesson["score"] < WEAK_BELOW
        lesson["revise"].sort(key=lambda m: m["start"])
    return sorted(lessons.values(), key=lambda x: (x["score"], x["video_number"]))

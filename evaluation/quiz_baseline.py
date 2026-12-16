"""Measure how well the quiz writer works, so a changed or fine-tuned model can be compared.

    python -m evaluation.quiz_baseline --last 4 --out before.json

The test lessons are the last N imported lessons. Keep them out of any training data.
To compare two models, run this twice with the same --seed and a different
TUTOR_ANSWER_MODEL, then compare the numbers (and read some questions by hand).
"""

import argparse
import json
import random
import re
import time

from core import config, quiz, store


def normal(question: str) -> str:
    """The question without punctuation or capitals, to spot repeats."""
    return " ".join(re.findall(r"\w+", question.lower()))


def measure(course_id: str, video: dict, count: int, seed: int) -> dict:
    """Try the same chunks that quiz.create would try, and count what comes out."""
    rng = random.Random(seed)
    chunks = store.get_chunks(course_id, video["id"])
    tries = quiz.candidate_order(chunks, count, set(), rng)[:count * 3]

    questions, seconds = [], []
    for chunk in tries:
        started = time.time()
        item = quiz.write_question(chunk, rng)
        seconds.append(time.time() - started)
        if item:
            questions.append({**item, "start": int(chunk["start"])})

    seen, repeats = set(), 0
    for item in questions:
        key = normal(item["question"])
        repeats += key in seen
        seen.add(key)
    return {
        "lesson": video["number"],
        "title": video["title"],
        "attempts": len(tries),
        "passed": len(questions),
        "repeats": repeats,
        "seconds_per_attempt": round(sum(seconds) / len(seconds), 1) if seconds else 0,
        "questions": questions,
    }


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Measure the quiz writer on held-out lessons.")
    parser.add_argument("--course", help="course ID; the first course by default")
    parser.add_argument("--last", type=int, default=4, help="how many of the last lessons to use")
    parser.add_argument("--count", type=int, default=3, help="questions wanted per quiz")
    parser.add_argument("--seed", type=int, default=1, help="same seed = same chunks tried")
    parser.add_argument("--out", help="write the full results, with the questions, to this file")
    args = parser.parse_args(argv)

    courses = store.list_courses()
    course = next((c for c in courses if c["id"] == args.course), None) if args.course \
        else (courses[0] if courses else None)
    if course is None:
        raise SystemExit("No course found. Import a playlist first (see the README).")

    ready = sorted((v for v in course["videos"] if v["status"] == "indexed"),
                   key=lambda v: v["number"])
    lessons = ready[-args.last:]
    print(f"Model: {config.ANSWER_MODEL}   lessons: {[v['number'] for v in lessons]}   "
          f"seed: {args.seed}")

    results = []
    for video in lessons:
        result = measure(course["id"], video, args.count, args.seed)
        results.append(result)
        print(f"lesson {result['lesson']:>2}: {result['passed']}/{result['attempts']} passed, "
              f"{result['repeats']} repeated, {result['seconds_per_attempt']} s per attempt",
              flush=True)

    attempts = sum(r["attempts"] for r in results)
    passed = sum(r["passed"] for r in results)
    repeats = sum(r["repeats"] for r in results)
    print(f"\nTotal: {passed}/{attempts} attempts gave a question that passed every check "
          f"({100 * passed / attempts if attempts else 0:.0f}%), {repeats} repeated.")
    print("Passing the checks is not the same as being a good question: read some by hand.")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as file:
            json.dump({"model": config.ANSWER_MODEL, "seed": args.seed, "results": results},
                      file, ensure_ascii=False, indent=2)
        print(f"Full results written to {args.out}")


if __name__ == "__main__":
    main()

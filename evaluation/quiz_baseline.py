"""Measure how well the quiz writer works, so a changed or fine-tuned model can be compared.

    python -m evaluation.quiz_baseline --spread 4 --runs 3 --out before.json
    python -m evaluation.quiz_baseline --audit before.json      # no model needed

The test lessons are the last N imported lessons (--last) or N lessons spread evenly across
the course (--spread, fairer: the last lessons are often practice sets and projects). Keep
them out of any training data. The model gives different replies each time, so use --runs 3
or more and compare averages. To compare two models, use the same --seed and lessons and a
different TUTOR_ANSWER_MODEL, or with TUTOR_LLM_PROVIDER=claude for the hosted model.
"""

import argparse
import json
import random
import re
import time

from core import llm, ollama, quiz, store


def normal(question: str) -> str:
    """The question without punctuation or capitals, to spot repeats."""
    return " ".join(re.findall(r"\w+", question.lower()))


def measure(course_id: str, video: dict, count: int, seed: int) -> dict:
    """Try the same chunks that quiz.create would try, and count what comes out."""
    rng = random.Random(seed)
    tries = quiz.sources_for(course_id, video["id"], count, set(), rng)[:count * 3]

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


def choose_lessons(ready: list[dict], last: int, spread: int | None) -> list[dict]:
    """The last `last` lessons, or `spread` lessons spaced evenly across the course."""
    if not spread:
        return ready[-last:]
    if spread >= len(ready):
        return ready
    step = (len(ready) - 1) / (spread - 1) if spread > 1 else 0
    return [ready[round(i * step)] for i in range(spread)]


def audit(path: str) -> dict:
    """Count the questions in a results file that should not be shown to a student."""
    with open(path, encoding="utf-8") as file:
        saved = json.load(file)
    groups = [run["results"] for run in saved["runs"]] if "runs" in saved else [saved["results"]]
    questions = [q for results in groups for lesson in results for q in lesson["questions"]]
    flawed = [(q, quiz.flaw(q)) for q in questions if quiz.flaw(q)]
    print(f"{len(flawed)} of {len(questions)} questions that passed the checks have a flaw:")
    for item, reason in flawed:
        print(f"  - {item['question']}  ({reason})")
    return {"questions": len(questions), "flawed": len(flawed)}


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Measure the quiz writer on held-out lessons.")
    parser.add_argument("--course", help="course ID; the first course by default")
    parser.add_argument("--last", type=int, default=4, help="use the last N lessons")
    parser.add_argument("--spread", type=int, help="use N lessons spread across the course")
    parser.add_argument("--count", type=int, default=3, help="questions wanted per quiz")
    parser.add_argument("--seed", type=int, default=1, help="same seed = same chunks tried")
    parser.add_argument("--runs", type=int, default=1, help="repeat, with seeds seed, seed+1...")
    parser.add_argument("--ignore-usable", action="store_true",
                        help="accept complete questions even if the model said usable=false")
    parser.add_argument("--out", help="write the full results, with the questions, to this file")
    parser.add_argument("--audit", metavar="FILE", help="only check a saved results file")
    args = parser.parse_args(argv)

    if args.audit:
        audit(args.audit)
        return
    if args.ignore_usable:
        quiz.TRUST_USABLE = False

    courses = store.list_courses()
    course = next((c for c in courses if c["id"] == args.course), None) if args.course \
        else (courses[0] if courses else None)
    if course is None:
        raise SystemExit("No course found. Import a playlist first (see the README).")

    ready = sorted((v for v in course["videos"] if v["status"] == "indexed"),
                   key=lambda v: v["number"])
    lessons = choose_lessons(ready, args.last, args.spread)
    print(f"Model: {llm.model_name()}   lessons: {[v['number'] for v in lessons]}   "
          f"ignore usable: {args.ignore_usable}")

    runs = []
    for run in range(args.runs):
        seed = args.seed + run
        results = []
        for video in lessons:
            try:
                result = measure(course["id"], video, args.count, seed)
            except ollama.OllamaError as error:
                raise SystemExit(f"The model could not be used: {error}")
            results.append(result)
            print(f"run {run + 1} lesson {result['lesson']:>2}: {result['passed']}/"
                  f"{result['attempts']} passed, {result['repeats']} repeated, "
                  f"{result['seconds_per_attempt']} s per attempt", flush=True)
        runs.append({"seed": seed, "results": results})

    attempts = [sum(r["attempts"] for r in run["results"]) for run in runs]
    passed = [sum(r["passed"] for r in run["results"]) for run in runs]
    for number, (done, tried) in enumerate(zip(passed, attempts), start=1):
        print(f"run {number}: {done}/{tried} ({100 * done / tried if tried else 0:.0f}%)")
    print(f"\nTotal: {sum(passed)}/{sum(attempts)} attempts gave a question that passed every "
          f"check ({100 * sum(passed) / sum(attempts) if sum(attempts) else 0:.0f}%).")
    print("Passing the checks is not the same as being a good question: read some by hand.")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as file:
            json.dump({"model": llm.model_name(), "ignore_usable": args.ignore_usable,
                       "runs": runs}, file, ensure_ascii=False, indent=2)
        print(f"Full results written to {args.out}")
        audit(args.out)


if __name__ == "__main__":
    main()

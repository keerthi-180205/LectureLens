"""Measure how often search finds the right lesson and moment.

    python -m evaluation.run                       # uses evaluation/questions.json

Each question lists the lesson numbers that teach it (an empty list means the course
does not cover it) and, optionally, the seconds where the explanation is.
"""

import argparse
import json
from pathlib import Path

from core import config, ollama, search, store

DEFAULT = Path(__file__).with_name("questions.json")
MODES = ("meaning", "keyword", "hybrid")


def overlaps(hit: dict, span: list[int]) -> bool:
    return hit["start"] < span[1] and hit["end"] > span[0]


def score(questions: list[dict], results: list[list[dict]]) -> dict:
    """`results[i]` are the search hits for `questions[i]`, best first."""
    lesson_ranks, moment_hits, rejected, unrelated = [], [], 0, 0
    misses = []
    for item, hits in zip(questions, results):
        if not item["lessons"]:
            unrelated += 1
            rejected += not hits
            continue
        rank = next((n for n, h in enumerate(hits, start=1)
                     if h["video_number"] in item["lessons"]), None)
        lesson_ranks.append(rank)
        if rank is None:
            misses.append(item["question"])
        if "span" in item:
            moment_hits.append(any(
                h["video_number"] == item["lessons"][0] and overlaps(h, item["span"])
                for h in hits
            ))

    covered = len(lesson_ranks)
    return {
        "covered": covered,
        "lesson_top1": sum(r == 1 for r in lesson_ranks),
        "lesson_found": sum(r is not None for r in lesson_ranks),
        "mrr": sum(1 / r for r in lesson_ranks if r) / covered if covered else 0,
        "moments": len(moment_hits),
        "moment_found": sum(moment_hits),
        "unrelated": unrelated,
        "rejected": rejected,
        "misses": misses,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", nargs="?", type=Path, default=DEFAULT)
    args = parser.parse_args()
    data = json.loads(args.file.read_text(encoding="utf-8"))
    course_id, questions = data["course_id"], data["questions"]

    course = store.get_course(course_id)
    if course is None:
        raise SystemExit("Import the course first (see README).")
    ready = {v["number"] for v in course["videos"] if v["status"] == "indexed"}
    needed = {n for q in questions for n in q["lessons"]}
    if needed - ready:
        raise SystemExit(f"Import these lessons first: {sorted(needed - ready)}")

    print(f"{len(questions)} questions, {len(ready)} lessons, top {config.TOP_K} results\n")
    for mode in MODES:
        results = [search.search(course_id, q["question"], mode=mode) for q in questions]
        s = score(questions, results)
        print(f"{mode}")
        print(f"  right lesson first     {s['lesson_top1']}/{s['covered']}")
        print(f"  right lesson in top 5  {s['lesson_found']}/{s['covered']}   MRR {s['mrr']:.2f}")
        print(f"  right moment in top 5  {s['moment_found']}/{s['moments']}")
        if mode != "keyword":
            print(f"  unrelated rejected     {s['rejected']}/{s['unrelated']}")
        for question in s["misses"]:
            print(f"    missed: {question}")

    # Shows whether MIN_SIMILARITY separates covered questions from unrelated ones.
    closest = {True: [], False: []}
    for item in questions:
        vector = ollama.embed([item["question"]])[0]
        closest[bool(item["lessons"])].append(
            store.nearest_chunks(course_id, vector, 1)[0]["similarity"])
    print(f"\nclosest-chunk similarity (cutoff is {config.MIN_SIMILARITY})")
    for covered, label in ((True, "covered"), (False, "unrelated")):
        if closest[covered]:
            values = closest[covered]
            print(f"  {label:10} lowest {min(values):.2f}  highest {max(values):.2f}")


if __name__ == "__main__":
    main()

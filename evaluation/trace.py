"""Show every step of a search, to see how a question finds its lesson.

    python -m evaluation.trace "What is type casting?"          # search only
    python -m evaluation.trace "What is type casting?" --ask    # also ask the model

This is a learning tool. It repeats the steps of core/search.py one by one and prints what
each step produced. Only the embedding model is needed, unless you add --ask.
"""

import argparse
import math
import time

from core import answer, chunking, config, ollama, search, store


def where(chunk: dict) -> str:
    return f"lesson {chunk['video_number']:>2} at {chunking.format_time(chunk['start']):>5}"


def preview(chunk: dict, width: int = 62) -> str:
    text = " ".join(chunk["text"].split())
    return text[:width] + ("..." if len(text) > width else "")


def heading(number: int, title: str):
    print(f"\n=== Step {number}: {title}")


def why_dropped(chunk: dict, chosen: list[dict]) -> str:
    """Roughly why pick_diverse() left this chunk out."""
    same_video = [c for c in chosen if c["video_id"] == chunk["video_id"]]
    if any(abs(c["start"] - chunk["start"]) < config.CHUNK_SECONDS for c in same_video):
        return "overlaps a moment that was already chosen"
    if len(same_video) >= config.MAX_PER_VIDEO:
        return f"that lesson already has {config.MAX_PER_VIDEO} moments"
    return f"the top {config.TOP_K} were already full"


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Show every step of a search.")
    parser.add_argument("question")
    parser.add_argument("--course", help="course (playlist) ID; the first course by default")
    parser.add_argument("--ask", action="store_true", help="also send the prompt to the model")
    parser.add_argument("--rows", type=int, default=6, help="rows to show in each table")
    args = parser.parse_args(argv)

    courses = store.list_courses()
    course = next((c for c in courses if c["id"] == args.course), None) if args.course \
        else (courses[0] if courses else None)
    if course is None:
        raise SystemExit("No course found. Import a playlist first (see the README).")
    course_id, question, rows = course["id"], args.question, args.rows
    print(f"Course:   {course['title']}\nQuestion: {question}")

    heading(1, "turn the question into numbers (an embedding)")
    vector = ollama.embed([question])[0]
    length = math.sqrt(sum(x * x for x in vector))
    print(f"{len(vector)} numbers, for example {[round(x, 3) for x in vector[:5]]} ...")
    print(f"vector length {length:.2f} (about 1, so comparing two vectors is a simple dot product)")

    heading(2, "find the chunks closest in meaning (vector search)")
    by_meaning = store.nearest_chunks(course_id, vector, config.CANDIDATES)
    for rank, c in enumerate(by_meaning[:rows], start=1):
        print(f"{rank:>3}. similarity {c['similarity']:.3f}  {where(c)}  {preview(c)}")
    best = by_meaning[0]["similarity"] if by_meaning else 0
    if best < config.MIN_SIMILARITY:
        print(f"Best similarity {best:.3f} is below the cutoff {config.MIN_SIMILARITY}: "
              "the course does not cover this, so the search stops and no model is called.")
        return
    print(f"Best similarity {best:.3f} passes the cutoff {config.MIN_SIMILARITY}.")

    heading(3, "find chunks that share words with the question (BM25 keyword search)")
    words = list(dict.fromkeys(search.tokenize(question)))  # each word once, in order
    print(f"words used after removing common ones: {words}")
    everything = store.get_chunks(course_id)
    ranked = search.bm25_rank(question, [f"{c['video_title']} {c['text']}" for c in everything])
    by_keyword = [everything[i] for i in ranked[:config.CANDIDATES]]
    if not by_keyword:
        print("No chunk contains any of these words (normal when the question is in English "
              "and the captions are in another language).")
    for rank, c in enumerate(by_keyword[:rows], start=1):
        haystack = set(search.tokenize(f"{c['video_title']} {c['text']}"))
        matched = [w for w in words if w in haystack]
        print(f"{rank:>3}. shares {matched}  {where(c)}  {preview(c, 40)}")

    heading(4, "merge both lists (reciprocal rank fusion: score = sum of 1 / (60 + rank))")
    order = search.merge_rankings([[c["id"] for c in by_meaning], [c["id"] for c in by_keyword]])
    found = {c["id"]: c for c in by_keyword}
    found.update({c["id"]: c for c in by_meaning})
    meaning_rank = {c["id"]: n for n, c in enumerate(by_meaning, start=1)}
    keyword_rank = {c["id"]: n for n, c in enumerate(by_keyword, start=1)}
    for place, chunk_id in enumerate(order[:rows + 2], start=1):
        m, k = meaning_rank.get(chunk_id), keyword_rank.get(chunk_id)
        score = sum(1 / (60 + r) for r in (m, k) if r)
        print(f"{place:>3}. score {score:.4f}  vector #{m or '-':<3} keyword #{k or '-':<3} "
              f"{where(found[chunk_id])}")

    heading(5, f"keep the best {config.TOP_K}, skipping repeats of the same moment")
    ordered = [found[i] for i in order]
    final = search.pick_diverse(ordered, config.TOP_K)
    for c in final:
        print(f"  KEEP  {where(c)}  {preview(c)}")
    for c in ordered[:rows + 4]:
        if c not in final:
            print(f"  skip  {where(c)}  because {why_dropped(c, final)}")

    heading(6, "the prompt the model would receive")
    prompt = answer.build_prompt(question, final)
    print(f"instructions ({len(answer.SYSTEM)} characters):")
    print("   " + answer.SYSTEM.splitlines()[0] + " ...")
    print(f"question and {len(final)} excerpts ({len(prompt)} characters):")
    print("   " + prompt[:420].replace("\n", "\n   ") + "\n   ...")

    if args.ask:
        heading(7, f"the model's reply ({config.ANSWER_MODEL})")
        started = time.time()
        try:
            reply = ollama.generate(prompt, answer.SYSTEM)
        except ollama.OllamaError as error:
            raise SystemExit(f"The model could not be used: {error}")
        print(f"({time.time() - started:.0f} seconds)\n{reply}")
        print("\nNOT_FOUND in the reply means the app shows 'closest moments', not an answer.")


if __name__ == "__main__":
    main()

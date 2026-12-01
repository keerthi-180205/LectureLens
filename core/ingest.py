"""Import a playlist: list videos, download captions, chunk, embed and save.

Command line:  python -m core.ingest "<playlist link>" [--limit N] [--reindex]
"""

import argparse
import sys
import time

from core import chunking, config, ollama, store, youtube


def index_video(course_id: str, video: dict) -> str:
    """Index one video and return its status: "indexed" or "no_captions"."""
    transcript = youtube.fetch_transcript(video["id"])
    chunks = chunking.make_chunks(transcript["snippets"]) if transcript else []
    if not chunks:
        return "no_captions"
    # The title is embedded with the text: titles are short, clean topic labels,
    # which helps when the captions are noisy or in another language.
    vectors = ollama.embed([f"{video['title']}\n{c['text']}" for c in chunks])
    store.save_chunks(course_id, video, chunks, vectors)
    return "indexed"


def import_course(url: str, limit: int | None = None, reindex: bool = False,
                  report=lambda done, total, message: None) -> dict:
    """Import the first `limit` videos (all by default). Safe to run again after a failure."""
    ollama.embed(["check"])  # fail now, not after downloading, if the model is unavailable
    listing = youtube.list_playlist(url)

    previous = store.get_course(listing["id"]) or {"videos": []}
    old_status = {v["id"]: v.get("status", "pending") for v in previous["videos"]}
    for video in listing["videos"]:
        video["status"] = old_status.get(video["id"], "pending")
    store.save_course(listing)

    selected = listing["videos"][:limit]
    for count, video in enumerate(selected, start=1):
        label = f"#{video['number']} {video['title']}"
        if not reindex and store.has_video(listing["id"], video["id"]):
            video["status"] = "indexed"
            report(count, len(selected), f"already imported: {label}")
            continue

        downloaded = (config.DATA_DIR / "transcripts" / f"{video['id']}.json").exists()
        try:
            video["status"] = index_video(listing["id"], video)
        except youtube.Blocked:
            store.save_course(listing)
            raise
        except youtube.YouTubeError as error:
            video["status"] = "failed"
            report(count, len(selected), f"failed: {label} ({error})")
        else:
            report(count, len(selected), f"{video['status']}: {label}")
        store.save_course(listing)

        if not downloaded and count < len(selected):
            time.sleep(config.FETCH_DELAY_SECONDS)

    store.save_course(listing)
    return listing


def main():
    parser = argparse.ArgumentParser(description="Import a YouTube playlist into the tutor.")
    parser.add_argument("url", help="playlist link or playlist ID")
    parser.add_argument("--limit", type=int, help="only import the first N videos")
    parser.add_argument("--reindex", action="store_true", help="rebuild videos already imported")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")

    try:
        course = import_course(
            args.url, args.limit, args.reindex,
            report=lambda done, total, message: print(f"[{done}/{total}] {message}", flush=True),
        )
    except (youtube.YouTubeError, ollama.OllamaError) as error:
        sys.exit(f"Import stopped: {error}")

    ready = sum(v["status"] == "indexed" for v in course["videos"])
    print(f"Done. {ready} of {len(course['videos'])} videos are ready in '{course['title']}'.")


if __name__ == "__main__":
    main()

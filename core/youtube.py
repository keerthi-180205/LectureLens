"""Everything that talks to YouTube: playlist listing and caption download."""

import json
import re
import shutil
import subprocess
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import (
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    YouTubeTranscriptApi,
    YouTubeTranscriptApiException,
)

from core import config

# Used when a video has several caption tracks; earlier entries win.
PREFERRED_LANGUAGES = ["en", "en-IN", "en-US", "hi", "kn", "ta", "te"]


class YouTubeError(Exception):
    """Something went wrong while reading from YouTube."""


class Blocked(YouTubeError):
    """YouTube is refusing requests from this machine; retrying now will not help."""


def playlist_id(url: str) -> str:
    """Return the playlist ID from a YouTube URL (or the ID itself)."""
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https"):
        host = (parsed.hostname or "").removeprefix("www.").removeprefix("m.")
        if host not in ("youtube.com", "youtu.be"):
            raise YouTubeError("That is not a YouTube link.")
        candidate = parse_qs(parsed.query).get("list", [""])[0]
    else:
        candidate = url
    if not re.fullmatch(r"[A-Za-z0-9_-]{12,64}", candidate):
        raise YouTubeError("No playlist ID found. Use a link that contains 'list=...'.")
    return candidate


def list_playlist(url: str) -> dict:
    """Return {"id", "title", "videos": [{"id", "title", "number", "duration"}]}."""
    pid = playlist_id(url)
    if not shutil.which("yt-dlp"):
        raise YouTubeError("yt-dlp is not installed. Run: pip install -r requirements.txt")

    # The URL is rebuilt from the validated ID, so user input never reaches yt-dlp as is.
    command = ["yt-dlp", "--flat-playlist", "-J", f"https://www.youtube.com/playlist?list={pid}"]
    try:
        run = subprocess.run(command, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired as error:
        raise YouTubeError("Listing the playlist took too long.") from error
    if run.returncode != 0:
        reason = (run.stderr.strip().splitlines() or ["unknown error"])[-1]
        raise YouTubeError(f"Could not read the playlist: {reason}")

    data = json.loads(run.stdout)
    videos = []
    for number, entry in enumerate(data.get("entries") or [], start=1):
        if not entry or entry.get("title") in ("[Private video]", "[Deleted video]"):
            continue
        videos.append({
            "id": entry["id"],
            "title": entry.get("title") or entry["id"],
            "number": number,
            "duration": entry.get("duration"),
        })
    if not videos:
        raise YouTubeError("The playlist has no public videos.")
    return {"id": pid, "title": data.get("title") or pid, "videos": videos}


def choose_track(tracks: list):
    """Pick the best caption track: human-written first, then by preferred language."""
    def rank(track):
        language = track.language_code
        position = (PREFERRED_LANGUAGES.index(language)
                    if language in PREFERRED_LANGUAGES else len(PREFERRED_LANGUAGES))
        return (track.is_generated, position)

    return min(tracks, key=rank) if tracks else None


def fetch_transcript(video_id: str) -> dict | None:
    """Return {"language", "generated", "snippets"} or None if the video has no captions.

    Results are saved to disk, so each video is downloaded only once.
    """
    cache = config.DATA_DIR / "transcripts" / f"{video_id}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))

    try:
        track = choose_track(list(YouTubeTranscriptApi().list(video_id)))
        if track is None:
            return None
        fetched = track.fetch()
    except (TranscriptsDisabled, NoTranscriptFound):
        return None
    except (IpBlocked, RequestBlocked) as error:
        raise Blocked(
            "YouTube blocked the caption request. Wait a few hours and run the import again; "
            "videos already downloaded are kept."
        ) from error
    except (YouTubeTranscriptApiException, OSError) as error:
        # OSError covers network failures raised by the underlying HTTP library.
        raise YouTubeError(f"{type(error).__name__} while fetching captions for {video_id}") from error

    transcript = {
        "language": track.language_code,
        "generated": track.is_generated,
        "snippets": [
            {"start": s.start, "duration": s.duration, "text": s.text} for s in fetched.snippets
        ],
    }
    cache.parent.mkdir(parents=True, exist_ok=True)
    temporary = cache.with_suffix(".tmp")
    temporary.write_text(json.dumps(transcript, ensure_ascii=False), encoding="utf-8")
    temporary.replace(cache)  # never leaves a half-written file behind
    return transcript


def watch_url(video_id: str, seconds: float) -> str:
    return f"https://www.youtube.com/watch?v={video_id}&t={int(seconds)}s"

from types import SimpleNamespace

import pytest

from core import chunking, youtube


def captions(count, step=5.0):
    return [{"start": i * step, "duration": step + 2, "text": f"line{i}"} for i in range(count)]


def test_chunks_cover_every_line_and_overlap():
    chunks = chunking.make_chunks(captions(40), window=50, overlap=10)
    words = {w for c in chunks for w in c["text"].split()}
    assert words == {f"line{i}" for i in range(40)}
    assert [c["start"] for c in chunks[:3]] == [0, 40, 80]
    assert "line8" in chunks[0]["text"] and "line8" in chunks[1]["text"]
    # No trailing chunk that only repeats the end of the previous one.
    assert not chunks[-2]["text"].endswith("line39")


def test_chunking_edge_cases():
    assert chunking.make_chunks([]) == []
    assert chunking.make_chunks([{"start": 0, "duration": 1, "text": "  "}]) == []
    far_apart = [{"start": s, "duration": 1, "text": "x"} for s in (0, 500, 1000)]
    assert [c["start"] for c in chunking.make_chunks(far_apart)] == [0, 500, 1000]
    with pytest.raises(ValueError):
        chunking.make_chunks(captions(3), window=10, overlap=10)


def test_format_time():
    assert chunking.format_time(5.9) == "0:05"
    assert chunking.format_time(125) == "2:05"
    assert chunking.format_time(3725) == "1:02:05"


@pytest.mark.parametrize("url", [
    "https://youtube.com/playlist?list=PLabcdefghij123&si=tracking",
    "https://www.youtube.com/watch?v=abc&list=PLabcdefghij123",
    "PLabcdefghij123",
])
def test_playlist_id(url):
    assert youtube.playlist_id(url) == "PLabcdefghij123"


@pytest.mark.parametrize("url", [
    "https://example.com/playlist?list=PLabcdefghij123",
    "https://www.youtube.com/watch?v=abc",
    "--exec=rm",
    "../../etc/passwd",
    "",
])
def test_playlist_id_rejects(url):
    with pytest.raises(youtube.YouTubeError):
        youtube.playlist_id(url)


def test_choose_track_prefers_manual_then_language():
    def track(language, generated):
        return SimpleNamespace(language_code=language, is_generated=generated)

    tracks = [track("en", True), track("fr", False), track("kn", False)]
    assert youtube.choose_track(tracks).language_code == "kn"
    assert youtube.choose_track([track("kn", True), track("en", True)]).language_code == "en"
    assert youtube.choose_track([]) is None

import pytest

from core import answer, ingest, ollama, search, store, youtube


def test_tokenize_keeps_kannada_words_whole():
    assert search.tokenize("ಸ್ಟಾಟಿಕ್ ಮೆಥಡ್ಸ್, static!") == ["ಸ್ಟಾಟಿಕ್", "ಮೆಥಡ್ಸ್", "static"]


def test_bm25_ranks_matching_documents_only():
    documents = ["a while loop", "method overloading", "loop loop loop"]
    assert search.bm25_rank("loop", documents) == [2, 0]
    assert search.bm25_rank("zebra", documents) == []
    assert search.bm25_rank("loop", []) == []


def test_merge_rankings_rewards_agreement():
    assert search.merge_rankings([["a", "b"], ["b", "c"]])[0] == "b"


def test_pick_diverse_drops_neighbours_and_limits_each_video():
    chunks = [{"video_id": "v", "start": s} for s in (0, 40, 120, 240, 360)]
    chosen = search.pick_diverse(chunks, top_k=5)
    assert [c["start"] for c in chosen] == [0, 120, 240]


def test_search_finds_the_right_moment(course):
    hits = search.search(course["id"], "what does a while loop check")
    assert hits[0]["video_id"] == "vidloops"
    assert "while loop checks" in hits[0]["text"]


def test_search_returns_nothing_for_unrelated_question(course):
    assert search.search(course["id"], "photosynthesis chlorophyll sunlight") == []


def test_search_stays_inside_the_course(course):
    assert search.search("PLanothercourse", "while loop") == []


def test_ask_does_not_call_model_when_nothing_matches(course):
    reply = answer.ask(course["id"], "photosynthesis chlorophyll sunlight")
    assert reply == {"found": False, "answer": answer.NOT_COVERED, "moments": []}


def test_ask_returns_answer_with_playable_moments(course, monkeypatch):
    monkeypatch.setattr(ollama, "generate", lambda prompt, system: "It checks first.")
    reply = answer.ask(course["id"], "what does a while loop check")
    assert reply["found"] and reply["answer"] == "It checks first."
    first = reply["moments"][0]
    assert first["url"].endswith(f"v=vidloops&t={first['start']}s")


def test_ask_when_model_cannot_answer(course, monkeypatch):
    monkeypatch.setattr(ollama, "generate", lambda prompt, system: "NOT_FOUND")
    reply = answer.ask(course["id"], "while loop")
    assert not reply["found"] and reply["answer"] == answer.ONLY_RELATED and reply["moments"]


# ---------------- importing ----------------

LISTING = {"id": "PLimport123456", "title": "Import", "videos": [
    {"id": "one", "title": "One", "number": 1},
    {"id": "two", "title": "Two", "number": 2},
    {"id": "three", "title": "Three", "number": 3},
]}


def fake_youtube(monkeypatch, transcripts):
    monkeypatch.setattr(youtube, "list_playlist",
                        lambda url: {**LISTING, "videos": [dict(v) for v in LISTING["videos"]]})

    def fetch(video_id):
        result = transcripts[video_id]
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(youtube, "fetch_transcript", fetch)


GOOD = {"language": "en", "generated": True,
        "snippets": [{"start": 0, "duration": 5, "text": "hello arrays"}]}


def statuses():
    return [v["status"] for v in store.get_course(LISTING["id"])["videos"]]


def test_import_records_each_outcome_and_can_resume(monkeypatch):
    fake_youtube(monkeypatch, {"one": GOOD, "two": None, "three": youtube.YouTubeError("net")})
    ingest.import_course("url")
    assert statuses() == ["indexed", "no_captions", "failed"]

    fake_youtube(monkeypatch, {"one": AssertionError("must be skipped"), "two": None,
                               "three": GOOD})
    ingest.import_course("url")
    assert statuses() == ["indexed", "no_captions", "indexed"]
    assert len(store.get_chunks(LISTING["id"])) == 2


def test_import_stops_when_blocked_but_keeps_progress(monkeypatch):
    fake_youtube(monkeypatch, {"one": GOOD, "two": youtube.Blocked("blocked"), "three": GOOD})
    with pytest.raises(youtube.Blocked):
        ingest.import_course("url")
    assert statuses() == ["indexed", "pending", "pending"]


def test_import_limit(monkeypatch):
    fake_youtube(monkeypatch, {"one": GOOD})
    ingest.import_course("url", limit=1)
    assert statuses() == ["indexed", "pending", "pending"]


def test_reindex_replaces_instead_of_duplicating(monkeypatch):
    fake_youtube(monkeypatch, {"one": GOOD})
    ingest.import_course("url", limit=1)
    ingest.import_course("url", limit=1, reindex=True)
    assert len(store.get_chunks(LISTING["id"])) == 1


@pytest.mark.parametrize("bad_id", ["../secret", "a/b", ""])
def test_course_id_cannot_escape_data_folder(bad_id):
    assert store.get_course(bad_id) is None

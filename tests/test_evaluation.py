from evaluation.run import score


def hit(number, start):
    return {"video_number": number, "start": start, "end": start + 50}


def test_score_counts_lessons_moments_and_rejections():
    questions = [
        {"question": "a", "lessons": [1], "span": [100, 200]},
        {"question": "b", "lessons": [2]},
        {"question": "c", "lessons": [3]},
        {"question": "d", "lessons": []},
    ]
    results = [[hit(1, 120)], [hit(9, 0), hit(2, 0)], [hit(9, 0)], []]
    s = score(questions, results)
    assert (s["covered"], s["lesson_top1"], s["lesson_found"]) == (3, 1, 2)
    assert (s["moments"], s["moment_found"]) == (1, 1)
    assert (s["unrelated"], s["rejected"]) == (1, 1)
    assert s["mrr"] == 0.5 and s["misses"] == ["c"]


def test_score_moment_outside_span_is_a_miss():
    s = score([{"question": "a", "lessons": [1], "span": [500, 600]}], [[hit(1, 0)]])
    assert s["moment_found"] == 0 and s["lesson_found"] == 1

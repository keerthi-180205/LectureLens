from evaluation import trace


def test_trace_shows_every_step(course, capsys):
    trace.main(["what does a while loop check", "--course", course["id"]])
    output = capsys.readouterr().out
    for step in range(1, 7):
        assert f"Step {step}:" in output
    assert "KEEP" in output and "Step 7" not in output  # the model is only called with --ask


def test_trace_stops_when_the_course_does_not_cover_the_question(course, capsys):
    trace.main(["photosynthesis chlorophyll sunlight", "--course", course["id"]])
    output = capsys.readouterr().out
    assert "below the cutoff" in output and "Step 3" not in output

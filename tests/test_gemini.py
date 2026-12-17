from types import SimpleNamespace

import pytest

from core import claude, config, gemini, llm, ollama, quiz


def reply(text="ok", finish="STOP"):
    return SimpleNamespace(text=text, candidates=[SimpleNamespace(finish_reason=finish)])


class ApiError(Exception):
    """Stands in for the SDK's error: it carries an HTTP-style code and a message."""

    def __init__(self, code, message=""):
        super().__init__(message)
        self.code, self.message = code, message


class FakeClient:
    def __init__(self, outcome):
        self.outcome, self.sent = outcome, []
        self.models = SimpleNamespace(generate_content=self.generate_content)

    def generate_content(self, **kwargs):
        self.sent.append(kwargs)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def use(monkeypatch, outcome):
    client = FakeClient(outcome)
    monkeypatch.setattr(gemini, "_client", lambda: client)
    return client


def test_the_request_has_the_model_instruction_and_no_temperature(monkeypatch):
    client = use(monkeypatch, reply('{"answer_index": 2}'))
    assert gemini.generate("a question", "be brief", temperature=0.9, max_tokens=40) \
        == '{"answer_index": 2}'

    sent = client.sent[0]
    assert sent["model"] == config.GEMINI_MODEL == "gemini-pro-latest"
    assert sent["contents"] == "a question"
    assert sent["config"]["system_instruction"] == "be brief"
    assert sent["config"]["max_output_tokens"] == gemini.MIN_TOKENS  # room for thinking
    assert "temperature" not in sent["config"] and "response_mime_type" not in sent["config"]


def test_a_schema_asks_for_json_without_limits_the_api_may_not_take(monkeypatch):
    client = use(monkeypatch, reply("{}"))
    gemini.generate("q", "s", schema=quiz.SCHEMA)
    options = client.sent[0]["config"]

    assert options["response_mime_type"] == "application/json"
    schema = options["response_json_schema"]
    assert schema["properties"]["options"] == {"type": "array", "items": {"type": "string"}}
    assert schema["properties"]["answer_index"] == {"type": "integer"}
    assert "minItems" in quiz.SCHEMA["properties"]["options"]  # the original is untouched


@pytest.mark.parametrize("response, message", [
    (reply("", "STOP"), "empty"),
    (reply("part of an answ", "MAX_TOKENS"), "cut off"),
    (reply("", "SAFETY"), "declined"),
    (SimpleNamespace(text=None, candidates=None), "empty"),
])
def test_a_failed_reply_is_a_bad_reply(monkeypatch, response, message):
    use(monkeypatch, response)
    with pytest.raises(ollama.BadReply, match=message):
        gemini.generate("q", "s")


@pytest.mark.parametrize("error, message", [
    (ApiError(403, "forbidden"), "GEMINI_API_KEY"),
    (ApiError(400, "API key not valid. Please pass a valid API key."), "GEMINI_API_KEY"),
    (ApiError(404, "no such model"), "not found"),
    (ApiError(429, "quota"), "quota"),
    (ApiError(400, "bad field"), "rejected"),
    (ApiError(503, "overloaded"), "HTTP 503"),
    (ConnectionError("down"), "Cannot reach"),
])
def test_errors_become_readable_messages(monkeypatch, error, message):
    monkeypatch.setattr(gemini.time, "sleep", lambda seconds: None)  # a 429 would wait
    use(monkeypatch, error)
    with pytest.raises(ollama.OllamaError, match=message):
        gemini.generate("q", "s")


def test_the_provider_setting_can_choose_gemini(monkeypatch):
    calls = []
    monkeypatch.setattr(ollama, "generate", lambda p, s, **o: calls.append("ollama") or "a")
    monkeypatch.setattr(gemini, "generate", lambda p, s, **o: calls.append("gemini") or "b")
    monkeypatch.setattr(claude, "generate", lambda p, s, **o: calls.append("claude") or "c")

    for provider, name, expected in (("ollama", config.ANSWER_MODEL, "a"),
                                     ("gemini", config.GEMINI_MODEL, "b"),
                                     ("claude", config.CLAUDE_MODEL, "c")):
        monkeypatch.setattr(config, "LLM_PROVIDER", provider)
        assert llm.generate("q", "s") == expected and llm.model_name() == name
    assert calls == ["ollama", "gemini", "claude"]


def test_an_unknown_provider_is_refused(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemni")
    with pytest.raises(ollama.OllamaError, match="Use ollama, gemini or claude"):
        llm.generate("q", "s")


def test_the_models_a_key_can_use_are_listed(monkeypatch, capsys):
    models = [SimpleNamespace(name="models/gemini-a", supported_actions=["generateContent"]),
              SimpleNamespace(name="models/embed-b", supported_actions=["embedContent"]),
              SimpleNamespace(name="models/gemini-c", supported_actions=None)]
    client = SimpleNamespace(models=SimpleNamespace(list=lambda: models))
    monkeypatch.setattr(gemini, "_client", lambda: client)

    assert gemini.text_models() == ["gemini-a", "gemini-c"]
    gemini.main([])
    assert "gemini-a" in capsys.readouterr().out


def test_the_baseline_stops_with_a_clear_message_when_the_model_fails(course, monkeypatch):
    from evaluation import quiz_baseline

    def broken(prompt, system, **options):
        raise ollama.OllamaError("Gemini model 'x' was not found.")

    monkeypatch.setattr(ollama, "generate", broken)
    with pytest.raises(SystemExit, match="could not be used: Gemini model 'x'"):
        quiz_baseline.main(["--course", course["id"], "--last", "1"])


@pytest.fixture
def key_file(tmp_path, monkeypatch):
    monkeypatch.setattr(gemini, "KEY_FILE", tmp_path / "private" / "gemini_key")
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    return gemini.KEY_FILE


def test_the_key_comes_from_the_environment_first_then_the_private_file(key_file, monkeypatch):
    assert gemini._api_key() is None
    gemini.save_key("AIza-file-key")
    assert gemini._api_key() == "AIza-file-key"

    monkeypatch.setenv("GEMINI_API_KEY", "paste-your-key-here")  # the instructions' placeholder
    assert gemini._api_key() == "AIza-file-key"
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-env-key")
    assert gemini._api_key() == "AIza-env-key"


def test_the_saved_key_is_private_and_never_printed(key_file, monkeypatch, capsys):
    monkeypatch.setattr(gemini.getpass, "getpass", lambda prompt: "AIza-secret-123")
    monkeypatch.setattr(gemini, "text_models", lambda: ["gemini-a", "gemini-b"])
    gemini.main(["--save-key"])

    assert key_file.read_text().strip() == "AIza-secret-123"
    assert (key_file.stat().st_mode & 0o777) == 0o600
    assert (key_file.parent.stat().st_mode & 0o777) == 0o700
    assert "AIza-secret-123" not in capsys.readouterr().out

    gemini.main(["--forget-key"])
    assert not key_file.exists()


@pytest.mark.parametrize("bad", ["", "  ", "two words", '"quoted"'])
def test_something_that_is_not_a_key_is_refused(key_file, bad):
    with pytest.raises(ValueError):
        gemini.save_key(bad)
    assert not key_file.exists()


class ReadTimeout(Exception):
    """Stands in for the HTTP library's timeout error."""


def test_a_call_that_takes_too_long_is_reported_as_a_busy_model(monkeypatch):
    use(monkeypatch, ReadTimeout("The read operation timed out"))
    with pytest.raises(ollama.OllamaError, match="did not answer in time"):
        gemini.generate("q", "s")


class Limited(ApiError):
    def __init__(self, delay="17s", quota="GenerateRequestsPerMinutePerProjectPerModel-FreeTier"):
        super().__init__(429, "quota")
        self.details = {"error": {"details": [
            {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
             "violations": [{"quotaId": quota}]},
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay}]}}


class Sequence:
    """A client whose calls fail with the given errors, then succeed."""

    def __init__(self, errors):
        self.errors, self.calls = list(errors), 0
        self.models = SimpleNamespace(generate_content=self.generate_content)

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return reply("done")


def test_a_per_minute_limit_is_waited_out_as_long_as_google_asks(monkeypatch):
    client = Sequence([Limited("17s"), Limited("3s")])
    waited = []
    monkeypatch.setattr(gemini, "_client", lambda: client)
    monkeypatch.setattr(gemini.time, "sleep", waited.append)

    assert gemini.generate("q", "s") == "done"
    assert waited == [18.0, 4.0] and client.calls == 3


def test_a_daily_limit_is_not_waited_for(monkeypatch):
    client = Sequence([Limited(quota="GenerateRequestsPerDayPerProjectPerModel-FreeTier")])
    monkeypatch.setattr(gemini, "_client", lambda: client)
    monkeypatch.setattr(gemini.time, "sleep", lambda s: pytest.fail("should not wait"))
    with pytest.raises(ollama.OllamaError, match="quota"):
        gemini.generate("q", "s")
    assert client.calls == 1


def test_waiting_stops_after_a_few_tries(monkeypatch):
    client = Sequence([Limited("1s") for _ in range(20)])
    monkeypatch.setattr(gemini, "_client", lambda: client)
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    with pytest.raises(ollama.OllamaError, match="quota"):
        gemini.generate("q", "s")
    assert client.calls == gemini.RATE_LIMIT_WAITS + 1

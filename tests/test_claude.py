import json
from types import SimpleNamespace

import pytest

from core import claude, config, llm, ollama, outline, quiz


def reply(text="ok", stop_reason="end_turn"):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)],
                           stop_reason=stop_reason)


class FakeClient:
    """Records the requests and answers each with the next reply in `replies`."""

    def __init__(self, replies):
        self.replies, self.sent = list(replies), []
        self.messages = SimpleNamespace(create=lambda **kw: self.answer("plain", kw))
        self.beta = SimpleNamespace(messages=SimpleNamespace(
            create=lambda **kw: self.answer("beta", kw)))

    def answer(self, endpoint, kwargs):
        self.sent.append((endpoint, kwargs))
        return self.replies.pop(0)


@pytest.fixture
def client(monkeypatch):
    fake = FakeClient([reply('{"answer_index": 2}')])
    monkeypatch.setattr(claude, "_client", lambda: fake)
    return fake


def test_the_request_has_the_model_effort_and_no_temperature(client, monkeypatch):
    monkeypatch.setattr(config, "CLAUDE_FALLBACKS", False)
    assert claude.generate("a question", "be brief", temperature=0.9, max_tokens=40) \
        == '{"answer_index": 2}'

    endpoint, sent = client.sent[0]
    assert endpoint == "plain"
    assert sent["model"] == config.CLAUDE_MODEL == "claude-opus-5-5"
    assert sent["system"] == "be brief"
    assert sent["messages"] == [{"role": "user", "content": "a question"}]
    assert sent["output_config"] == {"effort": config.CLAUDE_EFFORT}
    assert "temperature" not in sent
    assert sent["max_tokens"] == claude.MIN_TOKENS  # thinking needs room, so 40 is raised


def test_a_larger_token_limit_is_kept(client, monkeypatch):
    monkeypatch.setattr(config, "CLAUDE_FALLBACKS", False)
    claude.generate("q", "s", max_tokens=9000)
    assert client.sent[0][1]["max_tokens"] == 9000


def test_refusal_fallbacks_are_on_by_default_and_can_be_turned_off(client, monkeypatch):
    client.replies += [reply()]
    claude.generate("q", "s")
    endpoint, sent = client.sent[0]
    assert endpoint == "beta" and sent["fallbacks"] == "default"
    assert sent["betas"] == ["server-side-fallback-2026-07-01"]

    monkeypatch.setattr(config, "CLAUDE_FALLBACKS", False)
    claude.generate("q", "s")
    assert client.sent[-1][0] == "plain" and "fallbacks" not in client.sent[-1][1]


def test_the_schema_is_sent_without_limits_the_api_does_not_take(client, monkeypatch):
    monkeypatch.setattr(config, "CLAUDE_FALLBACKS", False)
    claude.generate("q", "s", schema=quiz.SCHEMA)
    sent = client.sent[0][1]["output_config"]["format"]

    assert sent["type"] == "json_schema"
    schema = sent["schema"]
    assert schema["additionalProperties"] is False
    assert schema["required"] == quiz.SCHEMA["required"]
    assert schema["properties"]["options"] == {"type": "array", "items": {"type": "string"}}
    assert schema["properties"]["answer_index"] == {"type": "integer"}
    assert "minItems" in quiz.SCHEMA["properties"]["options"]  # the original is untouched


@pytest.mark.parametrize("response, message", [
    (reply("", "end_turn"), "empty"),
    (reply("part of an answ", "max_tokens"), "cut off"),
    (reply("sorry", "refusal"), "declined"),
])
def test_a_failed_reply_is_a_bad_reply(client, monkeypatch, response, message):
    monkeypatch.setattr(config, "CLAUDE_FALLBACKS", False)
    client.replies[:] = [response]
    with pytest.raises(ollama.BadReply, match=message):
        claude.generate("q", "s")


def test_the_provider_setting_decides_who_answers(monkeypatch):
    calls = []
    monkeypatch.setattr(ollama, "generate", lambda p, s, **o: calls.append("ollama") or "a")
    monkeypatch.setattr(claude, "generate", lambda p, s, **o: calls.append("claude") or "b")

    assert llm.generate("q", "s") == "a" and llm.model_name() == config.ANSWER_MODEL
    monkeypatch.setattr(config, "LLM_PROVIDER", "claude")
    assert llm.generate("q", "s", schema={}) == "b" and llm.model_name() == config.CLAUDE_MODEL
    assert calls == ["ollama", "claude"]  # the Gemini route is tested in test_gemini.py


def test_each_model_keeps_its_own_lesson_outline(course, monkeypatch):
    from core import store

    written = []

    def generate(prompt, system, **options):
        written.append(llm.model_name())
        return json.dumps({"concepts": ["A for loop repeats a block of code"]})

    monkeypatch.setattr(ollama, "generate", generate)
    monkeypatch.setattr(claude, "generate", generate)
    chunks = store.get_chunks(course["id"], "vidloops")

    outline.get(course["id"], "vidloops", chunks)
    first_run = len(written)
    outline.get(course["id"], "vidloops", chunks)
    assert len(written) == first_run  # same model: read from disk

    monkeypatch.setattr(config, "LLM_PROVIDER", "claude")
    outline.get(course["id"], "vidloops", chunks)
    assert len(written) > first_run and written[-1] == config.CLAUDE_MODEL
    assert len(list((config.DATA_DIR / "outlines").glob("*.json"))) == 2


def test_a_login_problem_is_reported_as_a_readable_error(monkeypatch):
    import anthropic

    def create(**kwargs):
        raise anthropic.AnthropicError("user_oauth refresh failed")

    broken = SimpleNamespace(messages=SimpleNamespace(create=create))
    monkeypatch.setattr(claude, "_client", lambda: broken)
    monkeypatch.setattr(config, "CLAUDE_FALLBACKS", False)
    with pytest.raises(ollama.OllamaError, match="ant auth login"):
        claude.generate("q", "s")

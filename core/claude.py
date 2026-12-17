"""Ask Claude for text, with the same call shape as core/ollama.py.

Needs `pip install anthropic` and a login: `ant auth login`, or the ANTHROPIC_API_KEY variable.
Failures are reported with the same two exceptions as the local model (OllamaError for "cannot
be used", BadReply for "this one reply failed"), so the rest of the app handles both alike.
"""

from functools import lru_cache

from core import config, ollama

# Thinking tokens count toward max_tokens. The small limits used for the local model would
# leave no room for the reply, so this is the lowest limit sent.
MIN_TOKENS = 4096
# Length and range limits are not part of the structured-output schema. The app checks those
# itself (see quiz.parse_question), so they are removed before sending.
NOT_SENT = {"minItems", "maxItems", "minimum", "maximum"}


@lru_cache(maxsize=1)
def _client():
    try:
        import anthropic
    except ImportError as error:
        raise ollama.OllamaError(
            "The anthropic package is not installed. Run: pip install anthropic") from error
    return anthropic.Anthropic(max_retries=2, timeout=300.0)


def _simplify(schema):
    """The schema in the form structured outputs accept: no length limits, no extra keys."""
    if isinstance(schema, list):
        return [_simplify(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    result = {}
    for key, value in schema.items():
        if key in NOT_SENT:
            continue
        if key == "properties":
            result[key] = {name: _simplify(sub) for name, sub in value.items()}
        else:
            result[key] = _simplify(value)
    if result.get("type") == "object":
        result["additionalProperties"] = False
    return result


def generate(prompt: str, system: str, schema: dict | None = None, temperature: float = 0.2,
             max_tokens: int = config.MAX_REPLY_TOKENS) -> str:
    """Return Claude's reply. With `schema`, the reply is JSON in that shape.

    `temperature` is accepted for compatibility and not sent: the current Claude models
    do not take it. Raises BadReply when this one reply failed.
    """
    import anthropic

    request = {
        "model": config.CLAUDE_MODEL,
        "max_tokens": max(max_tokens, MIN_TOKENS),
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
        "output_config": {"effort": config.CLAUDE_EFFORT},
    }
    if schema:
        request["output_config"]["format"] = {"type": "json_schema",
                                              "schema": _simplify(schema)}

    client = _client()
    try:
        if config.CLAUDE_FALLBACKS:
            response = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **request)
        else:
            response = client.messages.create(**request)
    except anthropic.AuthenticationError as error:
        raise ollama.OllamaError("Claude did not accept the login. Run `ant auth login`, "
                                 "or set ANTHROPIC_API_KEY.") from error
    except anthropic.PermissionDeniedError as error:
        raise ollama.OllamaError("This Claude login is not allowed to use that model.") from error
    except anthropic.NotFoundError as error:
        raise ollama.OllamaError(f"Claude model '{config.CLAUDE_MODEL}' was not found.") from error
    except anthropic.BadRequestError as error:
        raise ollama.OllamaError(f"Claude rejected the request: {error.message}") from error
    except anthropic.RateLimitError as error:
        raise ollama.OllamaError("Claude is busy (rate limit). Try again shortly.") from error
    except anthropic.APIConnectionError as error:
        raise ollama.OllamaError("Cannot reach Claude. Check the internet connection.") from error
    except anthropic.APIStatusError as error:
        raise ollama.OllamaError(f"Claude had a problem (HTTP {error.status_code}).") from error
    except anthropic.AnthropicError as error:  # for example a saved login that has expired
        raise ollama.OllamaError(
            f"Claude could not be used: {error} (If the login expired, run `ant auth login`.)"
        ) from error

    if response.stop_reason == "refusal":
        raise ollama.BadReply("Claude declined this request.")
    if response.stop_reason == "max_tokens":
        raise ollama.BadReply("Claude's reply was cut off.")
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    if not text:
        raise ollama.BadReply("Claude returned an empty reply.")
    return text

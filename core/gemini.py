"""Ask Gemini for text, with the same call shape as core/ollama.py.

Needs `pip install google-genai` and an API key in the GEMINI_API_KEY (or GOOGLE_API_KEY)
environment variable. Never put the key in the code or in a file that is committed.
Failures use the same two exceptions as the local model (OllamaError for "cannot be used",
BadReply for "this one reply failed"), so the rest of the app handles all providers alike.
"""

import getpass
import os
import time
from functools import lru_cache
from pathlib import Path

from core import config, ollama

# The key is read from GEMINI_API_KEY (or GOOGLE_API_KEY), or else from this private file in
# the home folder, which `python -m core.gemini --save-key` creates. It is never in the project.
KEY_FILE = Path.home() / ".config" / "lecturelens" / "gemini_key"

# Thinking tokens count toward the output limit, so the small limits made for the local
# model would leave no room for the reply. This is the lowest limit sent.
MIN_TOKENS = 4096
REQUEST_SECONDS = 60
RATE_LIMIT_WAITS = 6  # how many times to wait out a per-minute limit before giving up
# Length and range limits are checked by the app itself (see quiz.parse_question).
NOT_SENT = {"minItems", "maxItems", "minimum", "maximum"}
NO_KEY = ("No Gemini API key found. Run `python -m core.gemini --save-key`, "
          "or set GEMINI_API_KEY in your terminal.")
DECLINED = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}


def _api_key() -> str | None:
    """The key from the environment, or else from the private key file. None if neither."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = os.getenv(name, "").strip()
        if value and "paste-your" not in value:  # ignore the placeholder from the instructions
            return value
    try:
        return KEY_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def save_key(key: str) -> Path:
    """Keep the key in a file only this user can read. Returns the file's path."""
    key = key.strip()
    if not key or any(ch.isspace() or ch in "\"'" for ch in key):
        raise ValueError("That does not look like a key: it is empty or has spaces or quotes.")
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(key + "\n")
    os.chmod(KEY_FILE, 0o600)
    _client.cache_clear()
    return KEY_FILE


@lru_cache(maxsize=1)
def _client():
    try:
        from google import genai
    except ImportError as error:
        raise ollama.OllamaError(
            "The google-genai package is not installed. Run: pip install google-genai") from error
    key = _api_key()
    if not key:
        raise ollama.OllamaError(NO_KEY)
    from google.genai import types

    # Without a limit, a busy model can keep the call waiting for minutes (the SDK retries
    # quietly). Wait 60 seconds per try and try twice, then report the problem.
    return genai.Client(api_key=key, http_options=types.HttpOptions(
        timeout=REQUEST_SECONDS * 1000, retry_options=types.HttpRetryOptions(attempts=2)))


def _simplify(schema):
    """The schema without the length and range limits."""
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
    return result


def _rate_limit_wait(error: Exception) -> float | None:
    """Seconds to wait before trying again after a per-minute limit; None if waiting won't help.

    The free plan allows only a few requests per minute. Google says how long to wait. A
    daily limit is not worth waiting for, so it returns None.
    """
    if getattr(error, "code", None) != 429:
        return None
    details = getattr(error, "details", None)
    body = details.get("error", details) if isinstance(details, dict) else {}
    wait = 20.0  # used when Google gives no delay
    for item in body.get("details", []) or []:
        if not isinstance(item, dict):
            continue
        if item.get("@type", "").endswith("RetryInfo"):
            try:
                wait = float(str(item.get("retryDelay", "20s")).rstrip("s"))
            except ValueError:
                pass
        for violation in item.get("violations", []) or []:
            if "PerDay" in str(violation.get("quotaId", "")):
                return None
    return wait + 1


def _explain(error: Exception) -> ollama.OllamaError:
    """A readable message for a failed call. API errors carry an HTTP-style `code`."""
    code = getattr(error, "code", None)
    message = str(getattr(error, "message", "") or error)
    if code in (401, 403) or (code == 400 and "API key" in message):
        return ollama.OllamaError(
            f"Gemini did not accept the API key (HTTP {code}: {message[:200]}). "
            "Check GEMINI_API_KEY in your terminal.")
    if code == 404:
        return ollama.OllamaError(f"Gemini model '{config.GEMINI_MODEL}' was not found.")
    if code == 429:
        return ollama.OllamaError(
            f"Gemini is busy or the quota is used up (HTTP 429: {message[:200]}). "
            "Try again later, or use another model.")
    if code == 400:
        return ollama.OllamaError(f"Gemini rejected the request: {message[:200]}")
    if isinstance(code, int) and code >= 500:
        return ollama.OllamaError(f"Gemini had a problem (HTTP {code}).")
    if code is None and "timed out" in message.lower() or "timeout" in type(error).__name__.lower():
        return ollama.OllamaError(
            f"Gemini model '{config.GEMINI_MODEL}' did not answer in time. "
            "It may be busy: try again or choose another model (python -m core.gemini).")
    if code is None:
        return ollama.OllamaError("Cannot reach Gemini. Check the internet connection.")
    return ollama.OllamaError(f"Gemini could not be used: {message[:200]}")


def generate(prompt: str, system: str, schema: dict | None = None, temperature: float = 0.2,
             max_tokens: int = config.MAX_REPLY_TOKENS) -> str:
    """Return Gemini's reply. With `schema`, the reply is JSON in that shape.

    `temperature` is accepted for compatibility and not sent: the newer Gemini models work
    best at their default. Raises BadReply when this one reply failed.
    """
    options = {"system_instruction": system, "max_output_tokens": max(max_tokens, MIN_TOKENS)}
    if schema:
        options["response_mime_type"] = "application/json"
        options["response_json_schema"] = _simplify(schema)

    client = _client()
    for attempt in range(RATE_LIMIT_WAITS + 1):
        try:
            response = client.models.generate_content(
                model=config.GEMINI_MODEL, contents=prompt, config=options)
            break
        except Exception as error:  # the SDK raises its own error types; see _explain
            wait = _rate_limit_wait(error)
            if wait is None or attempt == RATE_LIMIT_WAITS:
                raise _explain(error) from error
            time.sleep(wait)  # a per-minute limit: wait as long as Google asks, then try again

    candidates = getattr(response, "candidates", None) or []
    reason = getattr(candidates[0], "finish_reason", None) if candidates else None
    reason = str(getattr(reason, "name", reason) or "")
    if reason == "MAX_TOKENS":
        raise ollama.BadReply("Gemini's reply was cut off.")
    if reason in DECLINED:
        raise ollama.BadReply("Gemini declined this request.")
    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise ollama.BadReply("Gemini returned an empty reply.")
    return text


def text_models() -> list[str]:
    """The models this API key can use for text, as names to put in TUTOR_GEMINI_MODEL."""
    names = []
    for model in _client().models.list():
        actions = getattr(model, "supported_actions", None)
        if actions is None or "generateContent" in actions:
            names.append(model.name.removeprefix("models/"))
    return names


def main(argv: list[str] | None = None):
    """python -m core.gemini [--save-key | --forget-key]: list the models this key can use."""
    import argparse

    parser = argparse.ArgumentParser(description="Check the Gemini key and list its models.")
    parser.add_argument("--save-key", action="store_true",
                        help="ask for the key (hidden) and keep it in a private file")
    parser.add_argument("--forget-key", action="store_true", help="delete the saved key file")
    args = parser.parse_args(argv)

    if args.forget_key:
        KEY_FILE.unlink(missing_ok=True)
        _client.cache_clear()
        print(f"Deleted {KEY_FILE}")
        return
    if args.save_key:
        try:
            path = save_key(getpass.getpass("Paste your Gemini API key (it is hidden): "))
        except ValueError as error:
            raise SystemExit(str(error))
        print(f"Saved to {path}. Only you can read it. Checking that it works...")

    try:
        names = text_models()
    except ollama.OllamaError as error:
        raise SystemExit(str(error))
    except Exception as error:
        raise SystemExit(str(_explain(error)))
    print("\n".join(names) or "No text models were listed for this key.")
    print("\nTo use one:  export TUTOR_GEMINI_MODEL=<name>   (and TUTOR_LLM_PROVIDER=gemini)")


if __name__ == "__main__":
    main()

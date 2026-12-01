"""Small client for the local Ollama server, with readable errors."""

import time

import requests

from core import config

RETRY_DELAY_SECONDS = 5


class OllamaError(Exception):
    """The language model could not be used."""


class BadReply(OllamaError):
    """The model works, but this one reply failed. Another request may well succeed."""


def _post(path: str, payload: dict, timeout: int, retries: int = 1) -> dict:
    try:
        response = requests.post(f"{config.OLLAMA_URL}{path}", json=payload, timeout=timeout)
        body = response.json()
    except requests.ConnectionError as error:
        raise OllamaError("Ollama is not running. Start it with: ollama serve") from error
    except requests.Timeout as error:
        raise OllamaError("Ollama took too long to reply.") from error
    except (requests.RequestException, ValueError) as error:
        raise OllamaError(f"Unexpected reply from Ollama: {error}") from error

    if response.status_code != 200 or "error" in body:
        reason = str(body.get("error", f"HTTP {response.status_code}"))
        # The model process can be killed when the computer runs short of memory.
        # Ollama starts a new one for the next request, so one more try often works.
        if "unexpectedly stopped" in reason:
            if retries:
                time.sleep(RETRY_DELAY_SECONDS)
                return _post(path, payload, timeout, retries - 1)
            reason += " Closing other programs or using a smaller model may help."
        # Ollama aborts a reply when the model keeps producing the same thing.
        if "repeat limit" in reason:
            raise BadReply("The model got stuck repeating itself. Please try again.")
        if "not found" in reason:
            reason += f" (run: ollama pull {payload['model']})"
        raise OllamaError(f"Ollama error: {reason}")
    return body


def embed(texts: list[str], batch_size: int = 16) -> list[list[float]]:
    vectors = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        body = _post("/api/embed", {"model": config.EMBED_MODEL, "input": batch}, timeout=300)
        if len(body.get("embeddings", [])) != len(batch):
            raise OllamaError("Ollama returned the wrong number of embeddings.")
        vectors.extend(body["embeddings"])
    return vectors


def generate(prompt: str, system: str, schema: dict | None = None, temperature: float = 0.2,
             max_tokens: int = config.MAX_REPLY_TOKENS) -> str:
    """Return the model's reply. With `schema`, the reply is JSON in that shape.

    Raises BadReply when this particular reply failed.
    """
    payload = {
        "model": config.ANSWER_MODEL,
        "system": system,
        "prompt": prompt,
        "stream": False,
        "options": {
            "num_ctx": config.NUM_CTX,
            "num_predict": max_tokens,  # an upper limit on the length of the reply
            "temperature": temperature,
        },
    }
    if schema:
        payload["format"] = schema
    body = _post("/api/generate", payload, timeout=600)
    text = body.get("response", "").strip()
    if not text:
        raise BadReply("The model returned an empty reply.")
    return text

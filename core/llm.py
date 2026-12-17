"""Ask a language model for text. TUTOR_LLM_PROVIDER decides who answers.

    ollama (default): a model running on this computer, see core/ollama.py
    gemini:           the hosted Gemini API, see core/gemini.py
    claude:           the hosted Claude API, see core/claude.py

The rest of the app calls only this module, so changing the provider changes no other code.
"""

from core import claude, config, gemini, ollama

NAMES = {"ollama": "ANSWER_MODEL", "gemini": "GEMINI_MODEL", "claude": "CLAUDE_MODEL"}


def _provider():
    if config.LLM_PROVIDER not in NAMES:
        raise ollama.OllamaError(
            f"Unknown TUTOR_LLM_PROVIDER '{config.LLM_PROVIDER}'. Use ollama, gemini or claude.")
    return {"ollama": ollama, "gemini": gemini, "claude": claude}[config.LLM_PROVIDER]


def model_name() -> str:
    """The name of the model that writes answers, outlines and quizzes."""
    _provider()
    return getattr(config, NAMES[config.LLM_PROVIDER])


def generate(prompt: str, system: str, **options) -> str:
    """Return the model's reply. Options: schema, temperature, max_tokens (see ollama.generate)."""
    return _provider().generate(prompt, system, **options)

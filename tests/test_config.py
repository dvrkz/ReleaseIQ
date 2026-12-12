"""T007: AI limits and API-key handling in src/config.py."""
from src import config
from src.config import OpenRouterSettings


def test_ai_limits():
    assert config.AI_MAX_OUTPUT_TOKENS == 1200
    assert config.AI_TIMEOUT_SECONDS == 60
    assert config.AI_PROMPT_MAX_CHARS == 12000
    assert config.AI_MAX_ITEMS_PER_LIST == 25
    assert config.AI_TEXT_MAX_CHARS == 200


def test_repr_never_contains_the_key():
    settings = OpenRouterSettings(api_key="sk-or-secret123456", model="m")

    assert "secret123456" not in repr(settings)
    assert "secret123456" not in str(settings)


def test_placeholder_key_is_not_configured():
    assert OpenRouterSettings(api_key="your_openrouter_api_key_here", model="m").configured is False
    assert OpenRouterSettings(api_key="", model="m").configured is False
    assert OpenRouterSettings(api_key="sk-or-real", model="m").configured is True


def test_settings_read_environment(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-envkey123")
    monkeypatch.setenv("OPENROUTER_MODEL", "vendor/model-x")

    settings = config.get_openrouter_settings()

    assert settings.api_key == "sk-or-envkey123"
    assert settings.model == "vendor/model-x"

"""Central configuration for ReleaseIQ.

Secrets (the OpenRouter API key) are only ever read from environment
variables or the local ``.env`` file. They are never logged or shown in the UI.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
OUTPUT_DIR = BASE_DIR / "outputs"

# ---- Upload limits -------------------------------------------------------
MAX_UPLOAD_MB = 10
MAX_ROWS = 20_000
MAX_TEXT_LEN = 500  # characters kept from any free-text cell

# ---- Default release criteria -------------------------------------------
DEFAULT_MIN_PASS_RATE = 95.0
DEFAULT_MAX_CRITICAL = 0
DEFAULT_MAX_HIGH = 2
DEFAULT_MAX_BLOCKED = 0

# ---- Demo Data Generator (synthetic only, no AI in Phase 1) --------------
DEMO_MIN_ROWS = 1
DEMO_DEFAULT_TEST_ROWS = 30
DEMO_MAX_TEST_ROWS = 500
DEMO_DEFAULT_DEFECT_ROWS = 12
DEMO_MAX_DEFECT_ROWS = 300

# ---- Demo Data Generator: optional AI enrichment (Phase 2) ---------------
AI_DEMO_MAX_ITEMS = 25  # at most this many test scenarios and this many defect descriptions are enriched
AI_DEMO_MAX_OUTPUT_TOKENS = 1500
AI_DEMO_TEXT_MAX_CHARS = 110
AI_DEMO_MIN_TEXT_CHARS = 8
AI_DEMO_TEMPERATURE = 0.9  # higher than risk insights so repeated generations read differently

# ---- RAG -----------------------------------------------------------------
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
DEFAULT_SIMILARITY_THRESHOLD = 0.45
RAG_TOP_K = 3
RAG_MAX_CURRENT_DEFECTS = 30  # embed at most this many unresolved current defects

# ---- OpenRouter ----------------------------------------------------------
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODEL = "openai/gpt-6-luna-pro"
OPENROUTER_TIMEOUT_SECONDS = 60

# ---- AI request limits (see specs/001-release-readiness/contracts/ai-analysis.md) ----
AI_MAX_OUTPUT_TOKENS = 1200
AI_TIMEOUT_SECONDS = 60
AI_PROMPT_MAX_CHARS = 12000
AI_MAX_ITEMS_PER_LIST = 25
AI_TEXT_MAX_CHARS = 200
_PLACEHOLDER_KEYS = {"", "your_openrouter_api_key_here", "your-api-key", "changeme"}


@dataclass(frozen=True)
class OpenRouterSettings:
    api_key: str
    model: str
    timeout: int = OPENROUTER_TIMEOUT_SECONDS

    @property
    def configured(self) -> bool:
        return self.api_key.strip().lower() not in _PLACEHOLDER_KEYS

    def __repr__(self) -> str:  # never leak the key through logs / tracebacks
        return f"OpenRouterSettings(model={self.model!r}, api_key={'<set>' if self.configured else '<missing>'})"


def _env_value(name: str, file_values: dict) -> str:
    return (os.environ.get(name) or file_values.get(name) or "").strip()


def get_openrouter_settings() -> OpenRouterSettings:
    """Read settings at call time so edits to ``.env`` apply without a restart.

    Real environment variables take priority over the ``.env`` file.
    """
    file_values = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    return OpenRouterSettings(
        api_key=_env_value("OPENROUTER_API_KEY", file_values),
        model=_env_value("OPENROUTER_MODEL", file_values) or DEFAULT_OPENROUTER_MODEL,
    )

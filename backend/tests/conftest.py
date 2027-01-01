"""Root pytest configuration.

Forces the whole test session onto the dedicated ``agent_engine_test``
database and the offline fake LLM provider BEFORE any ``app.*`` module is
imported (``app.api.deps`` builds its engine from cached settings at import).
"""

from __future__ import annotations

import os
from pathlib import Path

# This file: backend/tests/conftest.py -> parents[1] == backend, [2] == repo.
_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_DIR.parent


def _load_root_dotenv() -> None:
    """Minimal .env loader (no third-party dependency) for local runs."""
    env_path = _REPO_ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_root_dotenv()

# Integration tests must never touch the dev database.
_test_database_url = os.environ.get("TEST_DATABASE_URL")
if _test_database_url:
    os.environ["DATABASE_URL"] = _test_database_url

# Tests are always offline and deterministic.
os.environ["LLM_PROVIDER"] = "fake"
os.environ["APP_ENV"] = "test"

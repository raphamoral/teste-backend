import os
import subprocess
import sys
from pathlib import Path

import pytest

# Um .env local mudaria os padrões que estes testes conferem.
pytestmark = pytest.mark.skipif(
    (Path(__file__).resolve().parent.parent / ".env").exists(),
    reason=".env local presente",
)


def _setting(expr: str, **env: str) -> str:
    clean = {k: v for k, v in os.environ.items() if not k.startswith("DJANGO_")}
    clean["DJANGO_SETTINGS_MODULE"] = "config.settings"
    code = f"from django.conf import settings; print({expr})"
    return subprocess.run(
        [sys.executable, "-c", code], env={**clean, **env}, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_debug_is_off_without_environment():
    assert _setting("settings.DEBUG") == "False"
    assert _setting("settings.DEBUG", DJANGO_DEBUG="True") == "True"


def test_secret_key_is_random_per_process_when_not_configured():
    first, second = _setting("settings.SECRET_KEY"), _setting("settings.SECRET_KEY")
    assert len(first) >= 50 and first != second
    assert _setting("settings.SECRET_KEY", DJANGO_SECRET_KEY="k" * 60) == "k" * 60

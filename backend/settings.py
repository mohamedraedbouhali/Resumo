"""Settings read from the environment, then from the project's .env file.

The navbar's "API key" dialog and the set_api_key.py script both write XAI_API_KEY / GROK_MODEL
here through save(). The file is read on every call, so a change takes effect at once in the running
server, whichever of the two made it. A variable set in the real environment (e.g. a Windows
environment variable) wins over .env until the app saves that setting.
"""

from __future__ import annotations

import os
import re

from pathlib import Path

from .paths import ROOT

ENV_FILE = Path(os.environ.get("RESUMO_ENV_FILE") or ROOT / ".env")  # override: tests, other installs
HEADER = "# Resumo settings. Written by the app (API key dialog). Keep this file private."


def read_env() -> dict[str, str]:
    out: dict[str, str] = {}
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def get(name: str, default: str = "") -> str:
    return os.environ.get(name) or read_env().get(name) or default


def save(**values: str | None) -> None:
    """Update .env in place: keeps other lines and comments, adds missing keys, removes empty ones."""
    clean = {k: (None if v is None else re.sub(r"\s+", "", v)) for k, v in values.items()}
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.is_file() else [HEADER]
    done: set[str] = set()
    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if key in clean and clean[key] is not None:
            done.add(key)
            if clean[key]:
                out.append(f"{key}={clean[key]}")
            continue  # an empty value removes the line
        out.append(line)
    for k, v in clean.items():
        if v and k not in done:
            out.append(f"{k}={v}")
    ENV_FILE.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
    # .env is now the source for these values: drop any copy in this process's environment, so a
    # later change to .env (the API key button, or set_api_key.py from a terminal) is seen at once.
    for k, v in clean.items():
        if v is not None:
            os.environ.pop(k, None)


def masked(value: str) -> str:
    return f"{value[:4]}…{value[-4:]}" if len(value) > 12 else ("set" if value else "")

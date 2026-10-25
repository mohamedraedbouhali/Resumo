"""Project paths. Importing this also makes cv_builder.py and tools/*.py importable."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profile"
OUTPUT = ROOT / "output"
FRONTEND = ROOT / "frontend"
FRONTEND_DIST = FRONTEND / "dist"  # npm run build
TOOLS = ROOT / "tools"
PREVIEWS = OUTPUT / "_previews"
USERS = ROOT / "data" / "users"  # one working folder per account (file mirrors)

for p in (str(ROOT), str(TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

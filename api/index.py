"""Vercel serverless entrypoint exposing the ZEPTO FLOWGUARD FastAPI app."""
from __future__ import annotations

import os
from pathlib import Path
import sys

os.environ.setdefault("VERCEL", "1")
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.api import app  # noqa: E402,F401

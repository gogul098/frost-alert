"""Puts the package folders on sys.path for scripts run from a checkout (same list as pytest's pythonpath)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIRS = (
    "shared",
    "services/farmers",
    "services/forecast",
    "services/forecast/model",
    "services/advisory",
    "web/api",
)

for folder in reversed(PACKAGE_DIRS):
    if str(ROOT / folder) not in sys.path:
        sys.path.insert(0, str(ROOT / folder))

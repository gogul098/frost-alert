"""Where data files live, in the Lambda bundle and in the repo.

Bundle (`.build/app/`, see scripts/build.sh): `frostkit/`, `model_data/`, `contracts/demo.json` side by side.
Repo: `shared/frostkit/`, `services/forecast/model/`, `contracts/`.
"""

from __future__ import annotations

import os
from pathlib import Path

_BESIDE = Path(__file__).resolve().parent.parent  # bundle root, or shared/ in the repo
_REPO = _BESIDE.parent


def _first_existing(*candidates: Path) -> Path:
    for path in candidates:
        if path.is_dir():
            return path
    raise FileNotFoundError("none of these folders exist: " + ", ".join(str(p) for p in candidates))


def model_dir() -> Path:
    """Model files (coefficients, accuracy, replay/, season/): `MODEL_DIR`, the bundle, or the repo."""
    if os.environ.get("MODEL_DIR"):
        return Path(os.environ["MODEL_DIR"])
    return _first_existing(_BESIDE / "model_data", _REPO / "services" / "forecast" / "model")


def contracts_dir() -> Path:
    """Contract samples: `FROST_CONTRACTS_DIR`, the bundle (demo.json only), or the repo."""
    if os.environ.get("FROST_CONTRACTS_DIR"):
        return Path(os.environ["FROST_CONTRACTS_DIR"])
    return _first_existing(_BESIDE / "contracts", _REPO / "contracts")

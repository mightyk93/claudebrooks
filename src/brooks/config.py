"""Load rules/params.yaml and compute a config hash for run reports."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PARAMS_PATH = ROOT / "rules" / "params.yaml"


def load_params(path: Path | str = PARAMS_PATH) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def config_hash(params: dict) -> str:
    """Hash of every rule. Ignores `frozen`, so freezing does not change the rules' identity."""
    blob = json.dumps({k: v for k, v in params.items() if k != "frozen"}, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:12]

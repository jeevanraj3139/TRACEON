from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

PLAYBOOKS_DIR = Path(__file__).parent


def load_playbook(failure_class: str) -> dict[str, Any]:
    path = PLAYBOOKS_DIR / f"{failure_class}.yaml"
    if not path.exists():
        path = PLAYBOOKS_DIR / "generic.yaml"
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def list_playbooks() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for p in sorted(PLAYBOOKS_DIR.glob("*.yaml")):
        with p.open("r", encoding="utf-8") as f:
            out[p.stem] = yaml.safe_load(f) or {}
    return out

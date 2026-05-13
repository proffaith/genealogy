"""Persistent configuration: API key + last-used folder.

Stored as plain JSON in the user's home directory under a hidden folder.
Plain text is fine for a single-user desktop app — the key is no more
exposed than any other file in the user's home directory.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def config_dir() -> Path:
    """Return the directory where config is stored, creating it if needed."""
    if os.name == "nt":  # Windows
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path.home()
    d = base / "FaithChartMaker"
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return config_dir() / "config.json"


def load_config() -> dict:
    path = config_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_config(cfg: dict) -> None:
    config_path().write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def get_api_key() -> str | None:
    return load_config().get("anthropic_api_key")


def set_api_key(key: str) -> None:
    cfg = load_config()
    cfg["anthropic_api_key"] = key.strip()
    save_config(cfg)

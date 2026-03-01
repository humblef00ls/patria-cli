"""XDG-compliant path management."""

from __future__ import annotations

import os
from pathlib import Path


def config_dir() -> Path:
    """Return the config directory (~/.config/patria/)."""
    base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    path = Path(base) / "patria"
    path.mkdir(parents=True, exist_ok=True)
    return path


def data_dir() -> Path:
    """Return the data directory (~/.local/share/patria/)."""
    base = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    path = Path(base) / "patria"
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_file() -> Path:
    """Return the path to config.toml."""
    return config_dir() / "config.toml"


def audit_log() -> Path:
    """Return the path to audit.log."""
    return data_dir() / "audit.log"

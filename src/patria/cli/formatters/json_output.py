"""JSON output helpers for agent-friendly output."""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from typing import Any


def _serialize(obj: Any) -> Any:
    """Convert dataclasses and other types to JSON-serializable form."""
    if is_dataclass(obj) and not isinstance(obj, type):
        return asdict(obj)
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if isinstance(obj, (list, tuple)):
        return [_serialize(item) for item in obj]
    return obj


def json_success(data: Any) -> str:
    """Format a success JSON response."""
    return json.dumps({"ok": True, "data": _serialize(data)}, default=str, indent=2)


def json_error(code: str, message: str, detail: dict[str, Any] | None = None) -> str:
    """Format an error JSON response."""
    error: dict[str, Any] = {"code": code, "message": message}
    if detail:
        error["detail"] = _serialize(detail)
    return json.dumps({"ok": False, "error": error}, default=str, indent=2)

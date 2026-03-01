"""Append-only audit log for all trading actions."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from patria.config.paths import audit_log


def log_action(
    action: str,
    *,
    contract: dict[str, Any] | None = None,
    order: dict[str, Any] | None = None,
    validation: dict[str, Any] | None = None,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> None:
    """Append an action to the audit log (JSON lines format)."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
    }
    if contract:
        entry["contract"] = contract
    if order:
        entry["order"] = order
    if validation:
        entry["validation"] = validation
    if result:
        entry["result"] = result
    if error:
        entry["error"] = error

    path = audit_log()
    with open(path, "a") as f:
        f.write(json.dumps(entry, default=str) + "\n")

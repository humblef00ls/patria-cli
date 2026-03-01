"""Structured error types with codes and exit codes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PatriaError(Exception):
    """Base error for all Patria errors."""

    message: str
    code: str = "GENERAL_ERROR"
    exit_code: int = 1
    detail: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return self.message


@dataclass
class ConnectionError(PatriaError):
    """Failed to connect to IB Gateway."""

    code: str = "CONNECTION_ERROR"
    exit_code: int = 3


@dataclass
class AmbiguousContractError(PatriaError):
    """Multiple contracts match — agent must disambiguate."""

    code: str = "AMBIGUOUS_CONTRACT"
    exit_code: int = 4
    candidates: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.detail = {"candidates": self.candidates}


@dataclass
class ValidationError(PatriaError):
    """Safety validation rejected the action."""

    code: str = "VALIDATION_ERROR"
    exit_code: int = 2


@dataclass
class OrderError(PatriaError):
    """Order placement or modification failed."""

    code: str = "ORDER_ERROR"
    exit_code: int = 1

"""Configurable trading limits."""

from __future__ import annotations

from dataclasses import dataclass

from patria.config.settings import Settings


@dataclass
class TradingLimits:
    """Trading limits derived from settings."""

    enabled: bool
    paper_only: bool
    max_order_pct: float
    require_confirmation: bool
    daily_order_limit: int

    @classmethod
    def from_settings(cls, settings: Settings) -> TradingLimits:
        return cls(
            enabled=settings.trading.enabled,
            paper_only=settings.trading.paper_only,
            max_order_pct=settings.trading.max_order_pct,
            require_confirmation=settings.trading.require_confirmation,
            daily_order_limit=settings.trading.daily_order_limit,
        )

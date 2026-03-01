"""Pre-trade safety validation.

All checks run before every order, even with --yes.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from patria.broker.types import Contract, Order, Quote
from patria.config.paths import data_dir
from patria.safety.limits import TradingLimits


@dataclass
class ValidationResult:
    """Result of pre-trade validation."""

    passed: bool = True
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "warnings": self.warnings,
            "errors": self.errors,
        }


def validate_order(
    limits: TradingLimits,
    contract: Contract,
    order: Order,
    quote: Quote | None = None,
    net_liquidation: float | None = None,
    is_live: bool = False,
) -> ValidationResult:
    """Run all pre-trade checks.

    Args:
        limits: Trading limits from config.
        contract: The contract to trade.
        order: The order to place.
        quote: Current market quote (for price sanity checks).
        net_liquidation: Account net liquidation value (for position size checks).
        is_live: Whether this is a live trading session (not paper).
    """
    result = ValidationResult()

    # Trading must be enabled
    if not limits.enabled:
        result.passed = False
        result.errors.append("Trading is disabled. Set trading.enabled = true in config.")
        return result

    # Paper-only check
    if limits.paper_only and is_live:
        result.passed = False
        result.errors.append(
            "Live trading blocked. Set trading.paper_only = false in config."
        )
        return result

    # Whole shares only for stocks
    if contract.secType == "STK" and order.totalQuantity != int(order.totalQuantity):
        result.passed = False
        result.errors.append(
            "Fractional shares not supported by IB API. Use whole share quantities."
        )

    # Extended hours + market order check
    if order.outsideRth and order.orderType == "MKT":
        result.passed = False
        result.errors.append(
            "Market orders not allowed outside regular trading hours. Use a limit order."
        )

    # Max order size check
    if net_liquidation and net_liquidation > 0 and quote:
        price = quote.last or quote.ask or quote.bid or 0
        if price > 0:
            order_value = price * order.totalQuantity
            if contract.secType == "OPT":
                multiplier = int(contract.tradingClass) if contract.tradingClass.isdigit() else 100
                order_value *= multiplier
            pct = order_value / net_liquidation
            if pct > limits.max_order_pct:
                result.passed = False
                result.errors.append(
                    f"Order value ({pct:.1%} of account) exceeds max_order_pct "
                    f"({limits.max_order_pct:.1%}). "
                    f"Order: {order_value:,.2f}, Account: {net_liquidation:,.2f}."
                )

    # Price sanity for limit orders
    if order.orderType == "LMT" and order.lmtPrice and quote:
        last = quote.last or quote.ask or quote.bid
        if last and last > 0:
            diff_pct = abs(order.lmtPrice - last) / last
            if diff_pct > 0.10:
                result.warnings.append(
                    f"Limit price {order.lmtPrice} is {diff_pct:.0%} away from "
                    f"last price {last}."
                )

    # Daily order limit
    daily_count = _get_daily_order_count()
    if daily_count >= limits.daily_order_limit:
        result.passed = False
        result.errors.append(
            f"Daily order limit reached ({limits.daily_order_limit}). "
            "Adjust daily_order_limit in config if needed."
        )

    # Duplicate detection (same contract+action+qty within 60 seconds)
    if _is_duplicate_order(contract, order):
        result.warnings.append(
            "Possible duplicate order detected (same contract, action, and quantity "
            "within 60 seconds)."
        )

    return result


def _get_daily_order_count() -> int:
    """Count orders placed today from audit log."""
    from patria.config.paths import audit_log

    log_path = audit_log()
    if not log_path.exists():
        return 0

    today = time.strftime("%Y-%m-%d")
    count = 0
    with open(log_path) as f:
        for line in f:
            try:
                entry = json.loads(line)
                if entry.get("action") == "place_order" and entry.get("timestamp", "").startswith(today):
                    count += 1
            except json.JSONDecodeError:
                continue
    return count


_recent_orders: list[tuple[float, str, str, float]] = []


def _is_duplicate_order(contract: Contract, order: Order) -> bool:
    """Check for duplicate orders within 60 seconds."""
    now = time.time()
    key = (contract.symbol, order.action, order.totalQuantity)

    # Clean old entries
    _recent_orders[:] = [
        (ts, sym, act, qty)
        for ts, sym, act, qty in _recent_orders
        if now - ts < 60
    ]

    for ts, sym, act, qty in _recent_orders:
        if sym == key[0] and act == key[1] and qty == key[2]:
            return True

    _recent_orders.append((now, key[0], key[1], key[2]))
    return False

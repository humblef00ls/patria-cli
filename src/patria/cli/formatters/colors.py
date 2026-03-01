"""Color helpers for gain/loss styling."""

from __future__ import annotations


def style_pnl(value: float | str) -> str:
    """Style a P&L value: green for gains, red for losses."""
    try:
        num = float(value)
    except (ValueError, TypeError):
        return str(value)

    if num > 0:
        return f"[green]+{num:,.2f}[/green]"
    elif num < 0:
        return f"[red]{num:,.2f}[/red]"
    else:
        return f"{num:,.2f}"


def format_currency(value: float | None, currency: str = "USD") -> str:
    """Format a currency value."""
    if value is None:
        return "N/A"
    return f"{value:,.2f} {currency}"

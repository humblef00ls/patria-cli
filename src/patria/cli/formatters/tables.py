"""Rich table helpers for human-readable output."""

from __future__ import annotations

from typing import Any, Sequence

from rich.console import Console
from rich.table import Table

from patria.cli.formatters.colors import style_pnl

console = Console()


def print_table(
    title: str,
    columns: list[tuple[str, str]],
    rows: Sequence[dict[str, Any]],
    *,
    pnl_fields: Sequence[str] = (),
) -> None:
    """Print a Rich table.

    Args:
        title: Table title.
        columns: List of (header, key) tuples.
        rows: List of dicts with data.
        pnl_fields: Keys that should be colored as P&L (green/red).
    """
    table = Table(title=title, show_header=True, header_style="bold cyan")
    for header, _ in columns:
        table.add_column(header)

    for row in rows:
        cells = []
        for _, key in columns:
            val = row.get(key, "")
            if key in pnl_fields and val is not None:
                cells.append(style_pnl(val))
            else:
                cells.append(str(val) if val is not None else "")
        table.add_row(*cells)

    console.print(table)


def print_kv(title: str, data: dict[str, Any], *, pnl_fields: Sequence[str] = ()) -> None:
    """Print key-value pairs in a styled format."""
    console.print(f"\n[bold cyan]{title}[/bold cyan]")
    for key, value in data.items():
        if key in pnl_fields and value is not None:
            styled = style_pnl(value)
            console.print(f"  [bold]{key}:[/bold] {styled}")
        else:
            console.print(f"  [bold]{key}:[/bold] {value}")
    console.print()

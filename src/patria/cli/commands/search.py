"""Search command: patria search SYMBOL."""

from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_success
from patria.cli.formatters.tables import print_table

app = typer.Typer(invoke_without_command=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


@app.callback(invoke_without_command=True)
def search(
    symbol: str = typer.Argument(help="Symbol to search for (e.g., AAPL, RIO)"),
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Security type: stock, option, future, forex"),
    exchange: Optional[str] = typer.Option(None, "--exchange", "-e", help="Filter by exchange (e.g., NYSE, LSE)"),
    currency: Optional[str] = typer.Option(None, "--currency", "-c", help="Filter by currency (e.g., USD, GBP)"),
) -> None:
    """Search for contracts matching a symbol.

    Returns all matching contracts with conId, exchange, and currency.
    Use the conId in subsequent commands for precise contract specification.

    Examples:
        patria search AAPL
        patria search RIO --exchange ASX --currency AUD
        patria search AAPL --type option
    """
    sec_type_map = {
        "stock": "STK",
        "option": "OPT",
        "future": "FUT",
        "forex": "CASH",
    }
    sec_type = sec_type_map.get(type, type) if type else None
    asyncio.run(_search(symbol, sec_type, exchange, currency))


async def _search(
    symbol: str,
    sec_type: str | None,
    exchange: str | None,
    currency: str | None,
) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.config.settings import get_settings

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()
        contracts = await client.search_contracts(
            symbol=symbol,
            sec_type=sec_type,
            exchange=exchange,
            currency=currency,
        )
        await client.disconnect()
    except Exception as e:
        from patria.cli.formatters.json_output import json_error
        if state.json_output:
            typer.echo(json_error("CONNECTION_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(3)

    data = [c.to_dict() for c in contracts]

    if state.json_output:
        typer.echo(json_success(data))
    else:
        if not contracts:
            console.print(f"No contracts found for [bold]{symbol}[/bold]")
            return

        print_table(
            title=f"Contracts matching '{symbol}'",
            columns=[
                ("ConID", "conId"),
                ("Symbol", "symbol"),
                ("Type", "secType"),
                ("Exchange", "exchange"),
                ("Primary", "primaryExchange"),
                ("Currency", "currency"),
            ],
            rows=data,
        )

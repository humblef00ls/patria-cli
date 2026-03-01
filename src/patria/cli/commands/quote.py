"""Quote command: patria quote SYMBOL."""

from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_error, json_success
from patria.cli.formatters.tables import print_kv

app = typer.Typer(invoke_without_command=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


@app.callback(invoke_without_command=True)
def quote(
    symbol: str = typer.Argument(help="Symbol to quote (e.g., AAPL)"),
    conid: Optional[int] = typer.Option(None, "--conid", help="Exact contract ID (bypasses disambiguation)"),
    exchange: Optional[str] = typer.Option(None, "--exchange", "-e", help="Exchange (e.g., NYSE)"),
    currency: Optional[str] = typer.Option(None, "--currency", "-c", help="Currency (e.g., USD)"),
    primary_exchange: Optional[str] = typer.Option(None, "--primary-exchange", help="Primary exchange"),
) -> None:
    """Get current market quote for a symbol.

    Shows bid, ask, last, volume, high, low, and close prices.

    Examples:
        patria quote AAPL
        patria quote AAPL --conid 265598
        patria quote RIO --exchange ASX --currency AUD
    """
    asyncio.run(_quote(symbol, conid, exchange, currency, primary_exchange))


async def _quote(
    symbol: str,
    conid: int | None,
    exchange: str | None,
    currency: str | None,
    primary_exchange: str | None,
) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.broker.types import Contract
    from patria.config.settings import get_settings

    settings = get_settings()
    client = create_broker(settings)

    contract = Contract(
        conId=conid or 0,
        symbol=symbol,
        secType="STK",
        exchange=exchange or settings.defaults.exchange,
        primaryExchange=primary_exchange or "",
        currency=currency or settings.defaults.currency,
    )

    try:
        await client.connect()

        # Qualify first to handle ambiguity
        from patria.utils.errors import AmbiguousContractError

        try:
            qualified = await client.qualify_contract(contract)
        except AmbiguousContractError as e:
            if state.json_output:
                typer.echo(json_error(e.code, e.message, e.detail))
            else:
                console.print(f"[red]Ambiguous contract:[/red] {e.message}")
                for c in e.candidates:
                    console.print(f"  conId={c['conId']} exchange={c.get('exchange', '?')} "
                                  f"currency={c.get('currency', '?')}")
            await client.disconnect()
            raise typer.Exit(4)

        quote_data = await client.get_quote(qualified)
        await client.disconnect()
    except typer.Exit:
        raise
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("CONNECTION_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(3)

    if state.json_output:
        typer.echo(json_success(quote_data.to_dict()))
    else:
        print_kv(
            title=f"Quote: {symbol}",
            data={
                "Bid": quote_data.bid,
                "Ask": quote_data.ask,
                "Last": quote_data.last,
                "Volume": quote_data.volume,
                "High": quote_data.high,
                "Low": quote_data.low,
                "Close": quote_data.close,
            },
        )

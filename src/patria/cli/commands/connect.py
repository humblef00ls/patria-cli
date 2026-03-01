"""Connection management commands: patria connect paper/live/status."""

from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_error, json_success
from patria.config.settings import get_settings

app = typer.Typer(no_args_is_help=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


@app.command()
def paper() -> None:
    """Connect to IB Gateway paper trading (port 7497)."""
    asyncio.run(_connect(port=7497, mode="paper"))


@app.command()
def live() -> None:
    """Connect to IB Gateway live trading (port 7496).

    Requires trading.paper_only = false in config.
    """
    settings = get_settings()
    if settings.trading.paper_only:
        state = _get_state()
        if state.json_output:
            typer.echo(json_error(
                "VALIDATION_ERROR",
                "Live trading blocked. Set trading.paper_only = false in config.",
            ))
        else:
            console.print("[red]Error:[/red] Live trading blocked. "
                          "Set trading.paper_only = false in config.")
        raise typer.Exit(2)
    asyncio.run(_connect(port=7496, mode="live"))


@app.command()
def status() -> None:
    """Show connection status."""
    asyncio.run(_status())


async def _connect(port: int, mode: str) -> None:
    state = _get_state()
    settings = get_settings()

    from patria.broker.tws.connection import IBConnection
    from patria.config.settings import TWSSettings

    tws = TWSSettings(
        host=settings.tws.host,
        port=port,
        client_id=settings.tws.client_id,
        timeout=settings.tws.timeout,
    )
    conn = IBConnection(tws)

    try:
        await conn.connect()
        account_ids = conn.ib.managedAccounts()
        server_time = await conn.ib.reqCurrentTimeAsync()

        data = {
            "connected": True,
            "mode": mode,
            "host": tws.host,
            "port": port,
            "clientId": tws.client_id,
            "accounts": account_ids,
            "serverTime": str(server_time),
        }

        if state.json_output:
            typer.echo(json_success(data))
        else:
            console.print(f"[green]Connected[/green] to IB Gateway ({mode})")
            console.print(f"  Host: {tws.host}:{port}")
            console.print(f"  Client ID: {tws.client_id}")
            console.print(f"  Accounts: {', '.join(account_ids)}")
            console.print(f"  Server time: {server_time}")

        await conn.disconnect()
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("CONNECTION_ERROR", str(e)))
        else:
            console.print(f"[red]Connection failed:[/red] {e}")
        raise typer.Exit(3)


async def _status() -> None:
    state = _get_state()
    settings = get_settings()

    from patria.broker.tws.connection import IBConnection

    conn = IBConnection(settings.tws)

    try:
        await conn.connect()
        account_ids = conn.ib.managedAccounts()
        server_time = await conn.ib.reqCurrentTimeAsync()

        data = {
            "connected": True,
            "host": settings.tws.host,
            "port": settings.tws.port,
            "clientId": settings.tws.client_id,
            "accounts": account_ids,
            "serverTime": str(server_time),
        }

        if state.json_output:
            typer.echo(json_success(data))
        else:
            console.print("[green]Connected[/green] to IB Gateway")
            console.print(f"  Host: {settings.tws.host}:{settings.tws.port}")
            console.print(f"  Client ID: {settings.tws.client_id}")
            console.print(f"  Accounts: {', '.join(account_ids)}")
            console.print(f"  Server time: {server_time}")

        await conn.disconnect()
    except Exception as e:
        data = {"connected": False, "error": str(e)}
        if state.json_output:
            typer.echo(json_success(data))
        else:
            console.print(f"[red]Not connected:[/red] {e}")

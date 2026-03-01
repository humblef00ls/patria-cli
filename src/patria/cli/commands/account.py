"""Account commands: patria account summary/positions."""

from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_error, json_success
from patria.cli.formatters.tables import print_kv, print_table

app = typer.Typer(no_args_is_help=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


@app.command()
def summary(
    currency: Optional[str] = typer.Option(None, "--currency", "-c", help="Display currency"),
) -> None:
    """Show account summary: net liquidation, buying power, cash, P&L.

    Examples:
        patria account summary
        patria account summary --json
    """
    asyncio.run(_summary(currency))


@app.command()
def positions(
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter: stock or option"),
) -> None:
    """Show all current positions.

    Examples:
        patria account positions
        patria account positions --type stock --json
    """
    asyncio.run(_positions(type))


async def _summary(currency: str | None) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.config.settings import get_settings

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()
        acct = await client.get_account_summary()
        await client.disconnect()
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("CONNECTION_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(3)

    if state.json_output:
        typer.echo(json_success(acct.to_dict()))
    else:
        print_kv(
            title=f"Account Summary — {acct.accountId}",
            data={
                "Net Liquidation": f"{acct.netLiquidation:,.2f} {acct.currency}",
                "Total Cash": f"{acct.totalCashValue:,.2f} {acct.currency}",
                "Buying Power": f"{acct.buyingPower:,.2f} {acct.currency}",
                "Gross Position Value": f"{acct.grossPositionValue:,.2f} {acct.currency}",
                "Init Margin Req": f"{acct.initMarginReq:,.2f} {acct.currency}",
                "Maint Margin Req": f"{acct.maintMarginReq:,.2f} {acct.currency}",
                "Unrealized P&L": acct.unrealizedPnL,
                "Realized P&L": acct.realizedPnL,
            },
            pnl_fields=("Unrealized P&L", "Realized P&L"),
        )


async def _positions(type_filter: str | None) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.config.settings import get_settings

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()
        pos_list = await client.get_positions()
        await client.disconnect()
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("CONNECTION_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(3)

    # Filter by type
    sec_type_map = {"stock": "STK", "option": "OPT"}
    if type_filter:
        sec_type = sec_type_map.get(type_filter, type_filter)
        pos_list = [p for p in pos_list if p.contract.secType == sec_type]

    if state.json_output:
        typer.echo(json_success([p.to_dict() for p in pos_list]))
    else:
        if not pos_list:
            console.print("No positions.")
            return

        rows = []
        for p in pos_list:
            pnl_pct = (
                ((p.marketPrice - p.avgCost) / p.avgCost * 100)
                if p.avgCost > 0
                else 0.0
            )
            rows.append({
                "symbol": p.contract.symbol,
                "secType": p.contract.secType,
                "qty": int(p.quantity),
                "avgCost": f"{p.avgCost:,.2f}",
                "mktPrice": f"{p.marketPrice:,.2f}",
                "mktValue": f"{p.marketValue:,.2f}",
                "pnl": p.unrealizedPnL,
                "pnlPct": f"{pnl_pct:.2f}%",
            })

        print_table(
            title="Positions",
            columns=[
                ("Symbol", "symbol"),
                ("Type", "secType"),
                ("Qty", "qty"),
                ("Avg Cost", "avgCost"),
                ("Mkt Price", "mktPrice"),
                ("Mkt Value", "mktValue"),
                ("P&L", "pnl"),
                ("P&L %", "pnlPct"),
            ],
            rows=rows,
            pnl_fields=("pnl",),
        )

"""Stock trading commands: patria stock buy/sell."""

from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_error, json_success
from patria.cli.formatters.tables import print_kv

app = typer.Typer(no_args_is_help=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


def _resolve_order_type(limit: float | None, stop: float | None) -> tuple[str, float | None, float | None]:
    """Determine order type from limit/stop flags."""
    if stop and limit:
        return "STP LMT", limit, stop
    elif stop:
        return "STP", None, stop
    elif limit:
        return "LMT", limit, None
    else:
        return "MKT", None, None


@app.command()
def buy(
    symbol: str = typer.Argument(help="Stock symbol (e.g., AAPL)"),
    qty: int = typer.Option(..., "--qty", "-q", help="Number of shares to buy (whole shares only)"),
    limit: Optional[float] = typer.Option(None, "--limit", "-l", help="Limit price (creates limit order)"),
    stop: Optional[float] = typer.Option(None, "--stop", help="Stop price (creates stop or stop-limit order)"),
    tif: str = typer.Option("DAY", "--tif", help="Time in force: DAY, GTC, IOC"),
    extended_hours: bool = typer.Option(False, "--extended-hours", help="Allow fills outside RTH (requires limit order)"),
    conid: Optional[int] = typer.Option(None, "--conid", help="Exact contract ID"),
    exchange: Optional[str] = typer.Option(None, "--exchange", "-e", help="Exchange (e.g., NYSE)"),
    primary_exchange: Optional[str] = typer.Option(None, "--primary-exchange", help="Primary exchange"),
    currency: Optional[str] = typer.Option(None, "--currency", "-c", help="Currency (e.g., USD)"),
) -> None:
    """Buy shares of a stock.

    Examples:
        patria stock buy AAPL --qty 10
        patria stock buy AAPL --qty 10 --limit 150
        patria stock buy AAPL --qty 10 --stop 140 --limit 145
        patria stock buy AAPL --qty 10 --conid 265598 --yes
    """
    order_type, lmt_price, aux_price = _resolve_order_type(limit, stop)
    asyncio.run(_trade(
        action="BUY", symbol=symbol, qty=qty,
        order_type=order_type, lmt_price=lmt_price, aux_price=aux_price,
        tif=tif, outside_rth=extended_hours,
        conid=conid, exchange=exchange, primary_exchange=primary_exchange, currency=currency,
    ))


@app.command()
def sell(
    symbol: str = typer.Argument(help="Stock symbol (e.g., AAPL)"),
    qty: int = typer.Option(..., "--qty", "-q", help="Number of shares to sell (whole shares only)"),
    limit: Optional[float] = typer.Option(None, "--limit", "-l", help="Limit price"),
    stop: Optional[float] = typer.Option(None, "--stop", help="Stop price"),
    tif: str = typer.Option("DAY", "--tif", help="Time in force: DAY, GTC, IOC"),
    extended_hours: bool = typer.Option(False, "--extended-hours", help="Allow fills outside RTH (requires limit order)"),
    conid: Optional[int] = typer.Option(None, "--conid", help="Exact contract ID"),
    exchange: Optional[str] = typer.Option(None, "--exchange", "-e", help="Exchange"),
    primary_exchange: Optional[str] = typer.Option(None, "--primary-exchange", help="Primary exchange"),
    currency: Optional[str] = typer.Option(None, "--currency", "-c", help="Currency"),
) -> None:
    """Sell shares of a stock.

    Examples:
        patria stock sell AAPL --qty 10
        patria stock sell AAPL --qty 10 --limit 160
    """
    order_type, lmt_price, aux_price = _resolve_order_type(limit, stop)
    asyncio.run(_trade(
        action="SELL", symbol=symbol, qty=qty,
        order_type=order_type, lmt_price=lmt_price, aux_price=aux_price,
        tif=tif, outside_rth=extended_hours,
        conid=conid, exchange=exchange, primary_exchange=primary_exchange, currency=currency,
    ))


async def _trade(
    action: str,
    symbol: str,
    qty: int,
    order_type: str,
    lmt_price: float | None,
    aux_price: float | None,
    tif: str,
    outside_rth: bool,
    conid: int | None,
    exchange: str | None,
    primary_exchange: str | None,
    currency: str | None,
) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.broker.types import Contract, Order
    from patria.config.settings import get_settings
    from patria.safety.audit import log_action
    from patria.safety.limits import TradingLimits
    from patria.safety.validator import validate_order
    from patria.utils.errors import AmbiguousContractError

    settings = get_settings()
    client = create_broker(settings)
    limits = TradingLimits.from_settings(settings)

    contract = Contract(
        conId=conid or 0,
        symbol=symbol,
        secType="STK",
        exchange=exchange or settings.defaults.exchange,
        primaryExchange=primary_exchange or "",
        currency=currency or settings.defaults.currency,
    )

    order = Order(
        action=action,
        totalQuantity=float(qty),
        orderType=order_type,
        lmtPrice=lmt_price,
        auxPrice=aux_price,
        tif=tif,
        outsideRth=outside_rth,
    )

    try:
        await client.connect()

        # Qualify contract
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

        # Get quote for preview and validation
        quote_data = await client.get_quote(qualified)

        # Get account info for position size check
        summary = await client.get_account_summary()
        is_live = settings.tws.port == 7496

        # Validate
        validation = validate_order(
            limits=limits,
            contract=qualified,
            order=order,
            quote=quote_data,
            net_liquidation=summary.netLiquidation,
            is_live=is_live,
        )

        if not validation.passed:
            log_action("place_order", contract=qualified.to_dict(), order=order.to_dict(),
                       validation=validation.to_dict(), error="Validation failed")
            if state.json_output:
                typer.echo(json_error("VALIDATION_ERROR", "; ".join(validation.errors),
                                      {"validation": validation.to_dict()}))
            else:
                console.print("[red]Order rejected:[/red]")
                for err in validation.errors:
                    console.print(f"  - {err}")
            await client.disconnect()
            raise typer.Exit(2)

        # Preview
        price = quote_data.last or quote_data.ask or quote_data.bid or 0
        est_cost = price * qty

        if not state.yes and settings.trading.require_confirmation:
            if validation.warnings:
                for w in validation.warnings:
                    console.print(f"[yellow]Warning:[/yellow] {w}")

            console.print(f"\n[bold]{action}[/bold] {qty} x {qualified.symbol}")
            console.print(f"  Type: {order_type}")
            if lmt_price:
                console.print(f"  Limit: {lmt_price}")
            if aux_price:
                console.print(f"  Stop: {aux_price}")
            console.print(f"  Last price: {price}")
            console.print(f"  Est. cost: {est_cost:,.2f} {qualified.currency}")
            console.print(f"  Exchange: {qualified.exchange}")
            console.print(f"  TIF: {tif}")

            confirm = typer.confirm("Confirm order?")
            if not confirm:
                console.print("[yellow]Order cancelled.[/yellow]")
                await client.disconnect()
                raise typer.Exit(0)

        # Place order
        trade = await client.place_order(qualified, order)
        log_action("place_order", contract=qualified.to_dict(), order=order.to_dict(),
                   validation=validation.to_dict(), result=trade.to_dict())

        await client.disconnect()

        if state.json_output:
            typer.echo(json_success(trade.to_dict()))
        else:
            console.print(f"\n[green]Order placed[/green]")
            console.print(f"  Order ID: {trade.orderStatus.orderId}")
            console.print(f"  Status: {trade.orderStatus.status}")
            console.print(f"  {action} {qty} x {qualified.symbol} @ {order_type}")
            if trade.orderStatus.filled > 0:
                console.print(f"  Filled: {trade.orderStatus.filled} @ {trade.orderStatus.avgFillPrice}")

    except typer.Exit:
        raise
    except Exception as e:
        from patria.utils.errors import PatriaError

        log_action("place_order", contract=contract.to_dict(), order=order.to_dict(), error=str(e))
        if isinstance(e, PatriaError):
            if state.json_output:
                typer.echo(json_error(e.code, str(e), e.detail))
            else:
                console.print(f"[red]Error:[/red] {e}")
            raise typer.Exit(e.exit_code)
        if state.json_output:
            typer.echo(json_error("ORDER_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

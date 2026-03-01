"""Options trading commands: patria options chain/buy/sell/spread."""

from __future__ import annotations

import asyncio
import re
from typing import Optional

import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_error, json_success
from patria.cli.formatters.tables import print_table, print_kv

app = typer.Typer(no_args_is_help=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


@app.command()
def chain(
    symbol: str = typer.Argument(help="Underlying symbol (e.g., AAPL)"),
    expiry: Optional[str] = typer.Option(None, "--expiry", help="Filter to expiration (YYYYMMDD)"),
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter: call or put"),
    strikes: Optional[int] = typer.Option(None, "--strikes", "-s", help="Show nearest N strikes to current price"),
    exchange: Optional[str] = typer.Option(None, "--exchange", "-e", help="Exchange (e.g., CBOE)"),
    greeks: bool = typer.Option(False, "--greeks", "-g", help="Include Greeks (slower, requires market data)"),
) -> None:
    """Display available options expirations and strikes.

    Examples:
        patria options chain AAPL
        patria options chain AAPL --expiry 20260320 --type call --strikes 5
        patria options chain AAPL --expiry 20260320 --greeks
    """
    asyncio.run(_chain(symbol, expiry, type, strikes, exchange, greeks))


@app.command()
def buy(
    symbol: str = typer.Argument(help="Underlying symbol"),
    expiry: str = typer.Option(..., "--expiry", help="Expiration date (YYYYMMDD)"),
    strike: float = typer.Option(..., "--strike", help="Strike price"),
    right: str = typer.Option(..., "--right", "-r", help="call or put"),
    qty: int = typer.Option(..., "--qty", "-q", help="Number of contracts"),
    limit: Optional[float] = typer.Option(None, "--limit", "-l", help="Limit price"),
    tif: str = typer.Option("DAY", "--tif", help="Time in force: DAY, GTC"),
    conid: Optional[int] = typer.Option(None, "--conid", help="Exact contract ID"),
    exchange: Optional[str] = typer.Option(None, "--exchange", "-e", help="Exchange"),
    currency: Optional[str] = typer.Option(None, "--currency", "-c", help="Currency"),
) -> None:
    """Buy option contracts.

    Examples:
        patria options buy AAPL --expiry 20260320 --strike 200 --right call --qty 1
        patria options buy AAPL --expiry 20260320 --strike 200 --right put --qty 1 --limit 5.00
    """
    right_code = "C" if right.lower() == "call" else "P"
    asyncio.run(_option_trade(
        action="BUY", symbol=symbol, expiry=expiry, strike=strike, right=right_code,
        qty=qty, limit=limit, tif=tif, conid=conid, exchange=exchange, currency=currency,
    ))


@app.command()
def sell(
    symbol: str = typer.Argument(help="Underlying symbol"),
    expiry: str = typer.Option(..., "--expiry", help="Expiration date (YYYYMMDD)"),
    strike: float = typer.Option(..., "--strike", help="Strike price"),
    right: str = typer.Option(..., "--right", "-r", help="call or put"),
    qty: int = typer.Option(..., "--qty", "-q", help="Number of contracts"),
    limit: Optional[float] = typer.Option(None, "--limit", "-l", help="Limit price"),
    tif: str = typer.Option("DAY", "--tif", help="Time in force: DAY, GTC"),
    conid: Optional[int] = typer.Option(None, "--conid", help="Exact contract ID"),
    exchange: Optional[str] = typer.Option(None, "--exchange", "-e", help="Exchange"),
    currency: Optional[str] = typer.Option(None, "--currency", "-c", help="Currency"),
) -> None:
    """Sell option contracts.

    Examples:
        patria options sell AAPL --expiry 20260320 --strike 200 --right call --qty 1
    """
    right_code = "C" if right.lower() == "call" else "P"
    asyncio.run(_option_trade(
        action="SELL", symbol=symbol, expiry=expiry, strike=strike, right=right_code,
        qty=qty, limit=limit, tif=tif, conid=conid, exchange=exchange, currency=currency,
    ))


def _parse_leg(spec: str) -> tuple[float, str]:
    """Parse a leg spec like '200c' or '210p' into (strike, right)."""
    match = re.match(r"^(\d+(?:\.\d+)?)\s*([cpCP])$", spec.strip())
    if not match:
        raise typer.BadParameter(f"Invalid leg spec '{spec}'. Use format: 200c or 210p")
    return float(match.group(1)), "C" if match.group(2).upper() == "C" else "P"


@app.command()
def spread(
    symbol: str = typer.Argument(help="Underlying symbol"),
    expiry: str = typer.Option(..., "--expiry", help="Expiration date (YYYYMMDD)"),
    type: str = typer.Option(..., "--type", "-t", help="Spread type: vertical, calendar, straddle, strangle"),
    buy_leg: str = typer.Option(..., "--buy", help="Buy leg (e.g., 200c)"),
    sell_leg: str = typer.Option(..., "--sell", help="Sell leg (e.g., 210c)"),
    qty: int = typer.Option(1, "--qty", "-q", help="Number of spreads"),
    limit: Optional[float] = typer.Option(None, "--limit", "-l", help="Net debit/credit limit"),
    buy_expiry: Optional[str] = typer.Option(None, "--buy-expiry", help="Buy leg expiry (for calendar spreads)"),
    sell_expiry: Optional[str] = typer.Option(None, "--sell-expiry", help="Sell leg expiry (for calendar spreads)"),
    exchange: Optional[str] = typer.Option(None, "--exchange", "-e", help="Exchange"),
    currency: Optional[str] = typer.Option(None, "--currency", "-c", help="Currency"),
) -> None:
    """Place a multi-leg options spread.

    Examples:
        patria options spread AAPL --expiry 20260320 --type vertical --buy 200c --sell 210c --qty 1
        patria options spread AAPL --expiry 20260320 --type vertical --buy 190p --sell 200p --qty 1 --limit 3.50
    """
    asyncio.run(_spread(
        symbol=symbol, expiry=expiry, spread_type=type,
        buy_spec=buy_leg, sell_spec=sell_leg, qty=qty, limit=limit,
        buy_expiry=buy_expiry, sell_expiry=sell_expiry,
        exchange=exchange, currency=currency,
    ))


async def _chain(
    symbol: str,
    expiry: str | None,
    option_type: str | None,
    num_strikes: int | None,
    exchange: str | None,
    greeks: bool,
) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.config.settings import get_settings

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()
        chain_data = await client.get_options_chain(symbol, exchange)
        await client.disconnect()
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("CONNECTION_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(3)

    if state.json_output:
        result = chain_data.to_dict()
        # Filter if requested
        if expiry:
            for c in result["chains"]:
                c["expirations"] = [e for e in c["expirations"] if e == expiry]
        typer.echo(json_success(result))
    else:
        if not chain_data.chains:
            console.print(f"No options chains found for [bold]{symbol}[/bold]")
            return

        for chain_params in chain_data.chains:
            expirations = list(chain_params.expirations)
            if expiry:
                expirations = [e for e in expirations if e == expiry]

            strikes = list(chain_params.strikes)
            if num_strikes:
                # Show nearest N strikes (centered around midpoint)
                mid = len(strikes) // 2
                start = max(0, mid - num_strikes // 2)
                strikes = strikes[start : start + num_strikes]

            console.print(f"\n[bold cyan]{symbol}[/bold cyan] — {chain_params.exchange} "
                          f"({chain_params.tradingClass})")
            console.print(f"  Expirations: {', '.join(expirations[:10])}"
                          f"{'...' if len(expirations) > 10 else ''}")
            console.print(f"  Strikes: {len(strikes)} available "
                          f"({strikes[0]} — {strikes[-1]})" if strikes else "  No strikes")


async def _option_trade(
    action: str,
    symbol: str,
    expiry: str,
    strike: float,
    right: str,
    qty: int,
    limit: float | None,
    tif: str,
    conid: int | None,
    exchange: str | None,
    currency: str | None,
) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.broker.types import OptionsContract, Order
    from patria.config.settings import get_settings
    from patria.safety.audit import log_action
    from patria.safety.limits import TradingLimits
    from patria.safety.validator import validate_order
    from patria.utils.errors import AmbiguousContractError

    settings = get_settings()
    client = create_broker(settings)
    limits = TradingLimits.from_settings(settings)

    contract = OptionsContract(
        conId=conid or 0,
        symbol=symbol,
        secType="OPT",
        exchange=exchange or "SMART",
        currency=currency or settings.defaults.currency,
        lastTradeDateOrContractMonth=expiry,
        strike=strike,
        right=right,
    )

    order_type = "LMT" if limit else "MKT"
    order = Order(
        action=action,
        totalQuantity=float(qty),
        orderType=order_type,
        lmtPrice=limit,
        tif=tif,
    )

    try:
        await client.connect()

        # Qualify
        try:
            qualified = await client.qualify_contract(contract)
        except AmbiguousContractError as e:
            if state.json_output:
                typer.echo(json_error(e.code, e.message, e.detail))
            else:
                console.print(f"[red]Ambiguous contract:[/red] {e.message}")
            await client.disconnect()
            raise typer.Exit(4)

        # Get quote for validation
        quote_data = await client.get_quote(qualified)
        summary = await client.get_account_summary()
        is_live = settings.tws.port == 7496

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
        multiplier = 100
        est_cost = price * qty * multiplier

        if not state.yes and settings.trading.require_confirmation:
            if validation.warnings:
                for w in validation.warnings:
                    console.print(f"[yellow]Warning:[/yellow] {w}")

            right_name = "Call" if right == "C" else "Put"
            console.print(f"\n[bold]{action}[/bold] {qty} x {symbol} {expiry} {strike} {right_name}")
            console.print(f"  Type: {order_type}")
            if limit:
                console.print(f"  Limit: {limit}")
            console.print(f"  Last: {price}")
            console.print(f"  Est. cost: {est_cost:,.2f} {qualified.currency}")
            console.print(f"  Max loss: {est_cost:,.2f}" if action == "BUY" else "")

            confirm = typer.confirm("Confirm order?")
            if not confirm:
                console.print("[yellow]Order cancelled.[/yellow]")
                await client.disconnect()
                raise typer.Exit(0)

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

    except typer.Exit:
        raise
    except Exception as e:
        log_action("place_order", contract=contract.to_dict(), order=order.to_dict(), error=str(e))
        if state.json_output:
            typer.echo(json_error("ORDER_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


async def _spread(
    symbol: str,
    expiry: str,
    spread_type: str,
    buy_spec: str,
    sell_spec: str,
    qty: int,
    limit: float | None,
    buy_expiry: str | None,
    sell_expiry: str | None,
    exchange: str | None,
    currency: str | None,
) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.broker.types import ComboLeg, Contract, OptionsContract, Order
    from patria.config.settings import get_settings
    from patria.safety.audit import log_action
    from patria.safety.limits import TradingLimits
    from patria.utils.errors import AmbiguousContractError

    settings = get_settings()
    client = create_broker(settings)

    buy_strike, buy_right = _parse_leg(buy_spec)
    sell_strike, sell_right = _parse_leg(sell_spec)

    buy_contract = OptionsContract(
        symbol=symbol,
        secType="OPT",
        exchange=exchange or "SMART",
        currency=currency or settings.defaults.currency,
        lastTradeDateOrContractMonth=buy_expiry or expiry,
        strike=buy_strike,
        right=buy_right,
    )

    sell_contract = OptionsContract(
        symbol=symbol,
        secType="OPT",
        exchange=exchange or "SMART",
        currency=currency or settings.defaults.currency,
        lastTradeDateOrContractMonth=sell_expiry or expiry,
        strike=sell_strike,
        right=sell_right,
    )

    try:
        await client.connect()

        # Qualify both legs
        try:
            buy_qualified = await client.qualify_contract(buy_contract)
            sell_qualified = await client.qualify_contract(sell_contract)
        except AmbiguousContractError as e:
            if state.json_output:
                typer.echo(json_error(e.code, e.message, e.detail))
            else:
                console.print(f"[red]Ambiguous contract:[/red] {e.message}")
            await client.disconnect()
            raise typer.Exit(4)

        # Build BAG contract
        bag_contract = Contract(
            symbol=symbol,
            secType="BAG",
            exchange=exchange or "SMART",
            currency=currency or settings.defaults.currency,
        )

        combo_legs = [
            ComboLeg(conId=buy_qualified.conId, ratio=1, action="BUY", exchange=exchange or "SMART"),
            ComboLeg(conId=sell_qualified.conId, ratio=1, action="SELL", exchange=exchange or "SMART"),
        ]

        order_type = "LMT" if limit else "MKT"
        order = Order(
            action="BUY",
            totalQuantity=float(qty),
            orderType=order_type,
            lmtPrice=limit,
            tif="DAY",
        )

        # Preview
        if not state.yes and settings.trading.require_confirmation:
            buy_right_name = "Call" if buy_right == "C" else "Put"
            sell_right_name = "Call" if sell_right == "C" else "Put"
            console.print(f"\n[bold]Spread: {spread_type.title()}[/bold]")
            console.print(f"  BUY  {qty} x {symbol} {buy_expiry or expiry} {buy_strike} {buy_right_name}")
            console.print(f"  SELL {qty} x {symbol} {sell_expiry or expiry} {sell_strike} {sell_right_name}")
            if limit:
                console.print(f"  Net limit: {limit}")

            confirm = typer.confirm("Confirm spread?")
            if not confirm:
                console.print("[yellow]Order cancelled.[/yellow]")
                await client.disconnect()
                raise typer.Exit(0)

        # Place the combo order
        # Attach combo legs to the contract via mappers
        import ib_async as ibasync
        from patria.broker.tws.mappers import to_ib_combo_legs, to_ib_order, from_ib_trade

        ib_bag = ibasync.Contract(
            symbol=symbol,
            secType="BAG",
            exchange=exchange or "SMART",
            currency=currency or settings.defaults.currency,
        )
        ib_bag.comboLegs = to_ib_combo_legs(combo_legs)
        ib_order = to_ib_order(order)

        trade = client.ib.placeOrder(ib_bag, ib_order)

        import asyncio as aio
        for _ in range(50):
            await aio.sleep(0.1)
            if trade.orderStatus.status in ("PendingSubmit", "PreSubmitted", "Submitted", "Filled"):
                break

        result = from_ib_trade(trade)
        log_action("place_spread", contract=bag_contract.to_dict(), order=order.to_dict(),
                   result=result.to_dict())

        await client.disconnect()

        if state.json_output:
            typer.echo(json_success(result.to_dict()))
        else:
            console.print(f"\n[green]Spread placed[/green]")
            console.print(f"  Order ID: {result.orderStatus.orderId}")
            console.print(f"  Status: {result.orderStatus.status}")

    except typer.Exit:
        raise
    except Exception as e:
        log_action("place_spread", error=str(e))
        if state.json_output:
            typer.echo(json_error("ORDER_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

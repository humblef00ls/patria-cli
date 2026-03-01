"""Order management commands: patria order list/status/cancel/modify."""

from __future__ import annotations

import asyncio
from typing import Optional

import typer
from rich.console import Console

from patria.cli.formatters.json_output import json_error, json_success
from patria.cli.formatters.tables import print_table

app = typer.Typer(no_args_is_help=True)
console = Console()


def _get_state() -> "patria.cli.app.State":
    from patria.cli.app import state
    return state


@app.command("list")
def list_orders() -> None:
    """List all open orders.

    Examples:
        patria order list
        patria order list --json
    """
    asyncio.run(_list_orders())


@app.command()
def status(
    order_id: int = typer.Argument(help="Order ID to check"),
) -> None:
    """Get detailed status of a specific order.

    Examples:
        patria order status 12345
    """
    asyncio.run(_order_status(order_id))


@app.command()
def cancel(
    order_id: Optional[int] = typer.Argument(None, help="Order ID to cancel"),
    all: bool = typer.Option(False, "--all", help="Cancel ALL open orders (requires --yes)"),
) -> None:
    """Cancel an order or all open orders.

    Examples:
        patria order cancel 12345
        patria order cancel --all --yes
    """
    if all:
        asyncio.run(_cancel_all())
    elif order_id is not None:
        asyncio.run(_cancel_order(order_id))
    else:
        console.print("Specify an order ID or use --all")
        raise typer.Exit(1)


@app.command()
def modify(
    order_id: int = typer.Argument(help="Order ID to modify"),
    limit: Optional[float] = typer.Option(None, "--limit", "-l", help="New limit price"),
    qty: Optional[int] = typer.Option(None, "--qty", "-q", help="New quantity"),
    tif: Optional[str] = typer.Option(None, "--tif", help="New time in force"),
) -> None:
    """Modify an existing order.

    Examples:
        patria order modify 12345 --limit 155
        patria order modify 12345 --qty 20
    """
    asyncio.run(_modify_order(order_id, limit, qty, tif))


async def _list_orders() -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.config.settings import get_settings

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()
        trades = await client.get_open_orders()
        await client.disconnect()
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("CONNECTION_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(3)

    data = [t.to_dict() for t in trades]

    if state.json_output:
        typer.echo(json_success(data))
    else:
        if not trades:
            console.print("No open orders.")
            return

        rows = []
        for t in trades:
            rows.append({
                "orderId": t.orderStatus.orderId,
                "symbol": t.contract.symbol,
                "secType": t.contract.secType,
                "action": t.order.action,
                "qty": int(t.order.totalQuantity),
                "filled": t.orderStatus.filled,
                "price": t.order.lmtPrice or t.order.auxPrice or "MKT",
                "status": t.orderStatus.status,
                "type": t.order.orderType,
            })

        print_table(
            title="Open Orders",
            columns=[
                ("Order ID", "orderId"),
                ("Symbol", "symbol"),
                ("Type", "secType"),
                ("Action", "action"),
                ("Qty", "qty"),
                ("Filled", "filled"),
                ("Price", "price"),
                ("Status", "status"),
                ("Order Type", "type"),
            ],
            rows=rows,
        )


async def _order_status(order_id: int) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.config.settings import get_settings

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()
        trade = await client.get_order_status(order_id)
        await client.disconnect()
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("ORDER_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

    if state.json_output:
        typer.echo(json_success(trade.to_dict()))
    else:
        print_kv(
            title=f"Order {order_id}",
            data={
                "Symbol": trade.contract.symbol,
                "Type": trade.contract.secType,
                "Action": trade.order.action,
                "Quantity": int(trade.order.totalQuantity),
                "Order Type": trade.order.orderType,
                "Limit Price": trade.order.lmtPrice,
                "Status": trade.orderStatus.status,
                "Filled": trade.orderStatus.filled,
                "Remaining": trade.orderStatus.remaining,
                "Avg Fill Price": trade.orderStatus.avgFillPrice,
            },
        )


async def _cancel_order(order_id: int) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.config.settings import get_settings
    from patria.safety.audit import log_action

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()
        await client.cancel_order(order_id)
        log_action("cancel_order", result={"orderId": order_id})
        await client.disconnect()
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("ORDER_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

    if state.json_output:
        typer.echo(json_success({"orderId": order_id, "status": "cancel_requested"}))
    else:
        console.print(f"[green]Cancel requested[/green] for order {order_id}")


async def _cancel_all() -> None:
    state = _get_state()

    if not state.yes:
        confirm = typer.confirm("Cancel ALL open orders?")
        if not confirm:
            console.print("[yellow]Cancelled.[/yellow]")
            raise typer.Exit(0)

    from patria.broker.factory import create_broker
    from patria.config.settings import get_settings
    from patria.safety.audit import log_action

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()
        await client.cancel_all_orders()
        log_action("cancel_all_orders")
        await client.disconnect()
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("ORDER_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

    if state.json_output:
        typer.echo(json_success({"status": "all_cancelled"}))
    else:
        console.print("[green]Global cancel requested[/green] for all open orders")


async def _modify_order(
    order_id: int,
    limit: float | None,
    qty: int | None,
    tif: str | None,
) -> None:
    state = _get_state()

    from patria.broker.factory import create_broker
    from patria.broker.types import Order
    from patria.config.settings import get_settings
    from patria.safety.audit import log_action

    settings = get_settings()
    client = create_broker(settings)

    try:
        await client.connect()

        # Get current order to build modification
        current = await client.get_order_status(order_id)

        new_order = Order(
            action=current.order.action,
            totalQuantity=float(qty) if qty else current.order.totalQuantity,
            orderType=current.order.orderType,
            lmtPrice=limit if limit is not None else current.order.lmtPrice,
            auxPrice=current.order.auxPrice,
            tif=tif or current.order.tif,
            outsideRth=current.order.outsideRth,
            orderId=order_id,
        )

        # Preview
        if not state.yes and settings.trading.require_confirmation:
            console.print(f"\n[bold]Modify Order {order_id}[/bold]")
            if limit is not None:
                console.print(f"  Limit: {current.order.lmtPrice} → {limit}")
            if qty:
                console.print(f"  Qty: {int(current.order.totalQuantity)} → {qty}")
            if tif:
                console.print(f"  TIF: {current.order.tif} → {tif}")

            confirm = typer.confirm("Confirm modification?")
            if not confirm:
                console.print("[yellow]Cancelled.[/yellow]")
                await client.disconnect()
                raise typer.Exit(0)

        trade = await client.modify_order(new_order)
        log_action("modify_order", order=new_order.to_dict(), result=trade.to_dict())
        await client.disconnect()

    except typer.Exit:
        raise
    except Exception as e:
        if state.json_output:
            typer.echo(json_error("ORDER_ERROR", str(e)))
        else:
            console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

    if state.json_output:
        typer.echo(json_success(trade.to_dict()))
    else:
        console.print(f"[green]Order {order_id} modified[/green]")
        console.print(f"  Status: {trade.orderStatus.status}")

"""MCP server wrapping broker logic for structured agent integration."""

from __future__ import annotations

import asyncio
from typing import Any

from patria.broker.factory import create_broker
from patria.broker.types import Contract, OptionsContract, Order
from patria.config.settings import get_settings
from patria.safety.audit import log_action
from patria.safety.limits import TradingLimits
from patria.safety.validator import validate_order


def run_server() -> None:
    """Launch the MCP server (stdio transport)."""
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("patria", description="AI-agent-friendly IB trading interface")

    @mcp.tool()
    async def search_contracts(
        symbol: str,
        type: str | None = None,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> list[dict[str, Any]]:
        """Search for tradeable contracts matching a symbol.

        Args:
            symbol: Ticker symbol (e.g., AAPL, RIO)
            type: Security type: STK, OPT, FUT, CASH
            exchange: Filter by exchange (e.g., NYSE, LSE)
            currency: Filter by currency (e.g., USD, GBP)

        Returns:
            List of matching contracts with conId for precise identification.
        """
        settings = get_settings()
        client = create_broker(settings)
        await client.connect()
        try:
            contracts = await client.search_contracts(symbol, type, exchange, currency)
            return [c.to_dict() for c in contracts]
        finally:
            await client.disconnect()

    @mcp.tool()
    async def get_quote(
        symbol: str | None = None,
        conid: int | None = None,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Get current market quote for a contract.

        Args:
            symbol: Ticker symbol
            conid: Exact contract ID (preferred, bypasses disambiguation)
            exchange: Exchange (e.g., NYSE)
            currency: Currency (e.g., USD)

        Returns:
            Quote with bid, ask, last, volume, high, low, close.
        """
        settings = get_settings()
        client = create_broker(settings)
        contract = Contract(
            conId=conid or 0,
            symbol=symbol or "",
            exchange=exchange or settings.defaults.exchange,
            currency=currency or settings.defaults.currency,
        )
        await client.connect()
        try:
            qualified = await client.qualify_contract(contract)
            quote = await client.get_quote(qualified)
            return quote.to_dict()
        finally:
            await client.disconnect()

    @mcp.tool()
    async def get_options_chain(
        symbol: str,
        expiry: str | None = None,
        type: str | None = None,
        strikes: int | None = None,
        exchange: str | None = None,
    ) -> dict[str, Any]:
        """Get available options chain (expirations and strikes) for a symbol.

        Args:
            symbol: Underlying symbol (e.g., AAPL)
            expiry: Filter to specific expiration (YYYYMMDD)
            type: Filter by right: C (call) or P (put)
            strikes: Show nearest N strikes to current price
            exchange: Exchange (e.g., CBOE)

        Returns:
            Options chain with available expirations and strikes per exchange.
        """
        settings = get_settings()
        client = create_broker(settings)
        await client.connect()
        try:
            chain = await client.get_options_chain(symbol, exchange)
            return chain.to_dict()
        finally:
            await client.disconnect()

    @mcp.tool()
    async def buy_stock(
        symbol: str,
        qty: int,
        limit: float | None = None,
        exchange: str | None = None,
        currency: str | None = None,
        conid: int | None = None,
    ) -> dict[str, Any]:
        """Buy shares of a stock. Whole shares only (no fractional).

        Args:
            symbol: Stock symbol (e.g., AAPL)
            qty: Number of shares to buy (whole number)
            limit: Limit price (omit for market order)
            exchange: Exchange (e.g., NYSE)
            currency: Currency (e.g., USD)
            conid: Exact contract ID (preferred for precision)

        Returns:
            Trade result with order status and fill details.
        """
        return await _stock_trade("BUY", symbol, qty, limit, exchange, currency, conid)

    @mcp.tool()
    async def sell_stock(
        symbol: str,
        qty: int,
        limit: float | None = None,
        exchange: str | None = None,
        currency: str | None = None,
        conid: int | None = None,
    ) -> dict[str, Any]:
        """Sell shares of a stock.

        Args:
            symbol: Stock symbol
            qty: Number of shares to sell
            limit: Limit price (omit for market order)
            exchange: Exchange
            currency: Currency
            conid: Exact contract ID

        Returns:
            Trade result with order status and fill details.
        """
        return await _stock_trade("SELL", symbol, qty, limit, exchange, currency, conid)

    @mcp.tool()
    async def buy_option(
        symbol: str,
        expiry: str,
        strike: float,
        right: str,
        qty: int,
        limit: float | None = None,
        conid: int | None = None,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Buy option contracts.

        Args:
            symbol: Underlying symbol (e.g., AAPL)
            expiry: Expiration date (YYYYMMDD)
            strike: Strike price
            right: C for call, P for put
            qty: Number of contracts
            limit: Limit price (omit for market order)
            conid: Exact contract ID
            exchange: Exchange
            currency: Currency

        Returns:
            Trade result with order status.
        """
        return await _option_trade("BUY", symbol, expiry, strike, right, qty, limit, conid, exchange, currency)

    @mcp.tool()
    async def sell_option(
        symbol: str,
        expiry: str,
        strike: float,
        right: str,
        qty: int,
        limit: float | None = None,
        conid: int | None = None,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Sell option contracts.

        Args:
            symbol: Underlying symbol
            expiry: Expiration date (YYYYMMDD)
            strike: Strike price
            right: C for call, P for put
            qty: Number of contracts
            limit: Limit price
            conid: Exact contract ID
            exchange: Exchange
            currency: Currency

        Returns:
            Trade result with order status.
        """
        return await _option_trade("SELL", symbol, expiry, strike, right, qty, limit, conid, exchange, currency)

    @mcp.tool()
    async def place_spread(
        symbol: str,
        expiry: str,
        spread_type: str,
        buy_leg: str,
        sell_leg: str,
        qty: int = 1,
        limit: float | None = None,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Place a multi-leg options spread.

        Args:
            symbol: Underlying symbol
            expiry: Expiration date (YYYYMMDD)
            spread_type: vertical, calendar, straddle, strangle
            buy_leg: Buy leg spec (e.g., "200c" for 200 strike call)
            sell_leg: Sell leg spec (e.g., "210c")
            qty: Number of spreads
            limit: Net debit/credit limit
            exchange: Exchange
            currency: Currency

        Returns:
            Trade result with order status.
        """
        import re

        def parse_leg(spec: str) -> tuple[float, str]:
            match = re.match(r"^(\d+(?:\.\d+)?)\s*([cpCP])$", spec.strip())
            if not match:
                raise ValueError(f"Invalid leg spec '{spec}'. Use format: 200c or 210p")
            return float(match.group(1)), "C" if match.group(2).upper() == "C" else "P"

        settings = get_settings()
        client = create_broker(settings)
        buy_strike, buy_right = parse_leg(buy_leg)
        sell_strike, sell_right = parse_leg(sell_leg)

        await client.connect()
        try:
            buy_contract = OptionsContract(
                symbol=symbol, secType="OPT", exchange=exchange or "SMART",
                currency=currency or settings.defaults.currency,
                lastTradeDateOrContractMonth=expiry, strike=buy_strike, right=buy_right,
            )
            sell_contract = OptionsContract(
                symbol=symbol, secType="OPT", exchange=exchange or "SMART",
                currency=currency or settings.defaults.currency,
                lastTradeDateOrContractMonth=expiry, strike=sell_strike, right=sell_right,
            )

            buy_q = await client.qualify_contract(buy_contract)
            sell_q = await client.qualify_contract(sell_contract)

            from patria.broker.types import ComboLeg
            import ib_async as ibasync
            from patria.broker.tws.mappers import to_ib_combo_legs, to_ib_order, from_ib_trade

            ib_bag = ibasync.Contract(
                symbol=symbol, secType="BAG",
                exchange=exchange or "SMART",
                currency=currency or settings.defaults.currency,
            )
            ib_bag.comboLegs = to_ib_combo_legs([
                ComboLeg(conId=buy_q.conId, ratio=1, action="BUY", exchange=exchange or "SMART"),
                ComboLeg(conId=sell_q.conId, ratio=1, action="SELL", exchange=exchange or "SMART"),
            ])

            order = Order(
                action="BUY", totalQuantity=float(qty),
                orderType="LMT" if limit else "MKT", lmtPrice=limit, tif="DAY",
            )
            ib_order = to_ib_order(order)
            trade = client.ib.placeOrder(ib_bag, ib_order)

            for _ in range(50):
                await asyncio.sleep(0.1)
                if trade.orderStatus.status in ("PendingSubmit", "PreSubmitted", "Submitted", "Filled"):
                    break

            result = from_ib_trade(trade)
            log_action("mcp_place_spread", result=result.to_dict())
            return result.to_dict()
        finally:
            await client.disconnect()

    @mcp.tool()
    async def list_orders() -> list[dict[str, Any]]:
        """List all open orders.

        Returns:
            List of open orders with status, contract, and fill details.
        """
        settings = get_settings()
        client = create_broker(settings)
        await client.connect()
        try:
            trades = await client.get_open_orders()
            return [t.to_dict() for t in trades]
        finally:
            await client.disconnect()

    @mcp.tool()
    async def cancel_order(order_id: int) -> dict[str, Any]:
        """Cancel an open order.

        Args:
            order_id: The order ID to cancel.

        Returns:
            Confirmation with order ID.
        """
        settings = get_settings()
        client = create_broker(settings)
        await client.connect()
        try:
            await client.cancel_order(order_id)
            log_action("mcp_cancel_order", result={"orderId": order_id})
            return {"orderId": order_id, "status": "cancel_requested"}
        finally:
            await client.disconnect()

    @mcp.tool()
    async def get_positions() -> list[dict[str, Any]]:
        """Get all current portfolio positions.

        Returns:
            List of positions with contract, quantity, cost, market value, P&L.
        """
        settings = get_settings()
        client = create_broker(settings)
        await client.connect()
        try:
            positions = await client.get_positions()
            return [p.to_dict() for p in positions]
        finally:
            await client.disconnect()

    @mcp.tool()
    async def account_summary() -> dict[str, Any]:
        """Get account summary.

        Returns:
            Account data: net liquidation, buying power, cash, margin, P&L.
        """
        settings = get_settings()
        client = create_broker(settings)
        await client.connect()
        try:
            summary = await client.get_account_summary()
            return summary.to_dict()
        finally:
            await client.disconnect()

    # --- Helpers ---

    async def _stock_trade(
        action: str, symbol: str, qty: int, limit: float | None,
        exchange: str | None, currency: str | None, conid: int | None,
    ) -> dict[str, Any]:
        settings = get_settings()
        client = create_broker(settings)
        limits = TradingLimits.from_settings(settings)

        contract = Contract(
            conId=conid or 0, symbol=symbol, secType="STK",
            exchange=exchange or settings.defaults.exchange,
            currency=currency or settings.defaults.currency,
        )
        order = Order(
            action=action, totalQuantity=float(qty),
            orderType="LMT" if limit else "MKT", lmtPrice=limit, tif="DAY",
        )

        await client.connect()
        try:
            qualified = await client.qualify_contract(contract)
            quote = await client.get_quote(qualified)
            summary = await client.get_account_summary()

            validation = validate_order(
                limits=limits, contract=qualified, order=order,
                quote=quote, net_liquidation=summary.netLiquidation,
                is_live=settings.tws.port == 7496,
            )
            if not validation.passed:
                log_action("mcp_place_order", contract=qualified.to_dict(),
                           order=order.to_dict(), validation=validation.to_dict(),
                           error="Validation failed")
                return {"ok": False, "error": {"code": "VALIDATION_ERROR",
                        "message": "; ".join(validation.errors),
                        "validation": validation.to_dict()}}

            trade = await client.place_order(qualified, order)
            log_action("mcp_place_order", contract=qualified.to_dict(),
                       order=order.to_dict(), result=trade.to_dict())
            return trade.to_dict()
        finally:
            await client.disconnect()

    async def _option_trade(
        action: str, symbol: str, expiry: str, strike: float, right: str,
        qty: int, limit: float | None, conid: int | None,
        exchange: str | None, currency: str | None,
    ) -> dict[str, Any]:
        settings = get_settings()
        client = create_broker(settings)
        limits = TradingLimits.from_settings(settings)

        contract = OptionsContract(
            conId=conid or 0, symbol=symbol, secType="OPT",
            exchange=exchange or "SMART",
            currency=currency or settings.defaults.currency,
            lastTradeDateOrContractMonth=expiry, strike=strike, right=right,
        )
        order = Order(
            action=action, totalQuantity=float(qty),
            orderType="LMT" if limit else "MKT", lmtPrice=limit, tif="DAY",
        )

        await client.connect()
        try:
            qualified = await client.qualify_contract(contract)
            quote = await client.get_quote(qualified)
            summary = await client.get_account_summary()

            validation = validate_order(
                limits=limits, contract=qualified, order=order,
                quote=quote, net_liquidation=summary.netLiquidation,
                is_live=settings.tws.port == 7496,
            )
            if not validation.passed:
                log_action("mcp_place_order", contract=qualified.to_dict(),
                           order=order.to_dict(), validation=validation.to_dict(),
                           error="Validation failed")
                return {"ok": False, "error": {"code": "VALIDATION_ERROR",
                        "message": "; ".join(validation.errors),
                        "validation": validation.to_dict()}}

            trade = await client.place_order(qualified, order)
            log_action("mcp_place_order", contract=qualified.to_dict(),
                       order=order.to_dict(), result=trade.to_dict())
            return trade.to_dict()
        finally:
            await client.disconnect()

    mcp.run(transport="stdio")

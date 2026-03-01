"""TWSClient — full BrokerClient implementation using ib_async."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import ib_async as ibasync

from patria.broker.types import (
    AccountSummary,
    Contract,
    OptionsChain,
    OptionsContract,
    OptionQuote,
    Order,
    Position,
    Quote,
    Trade,
)
from patria.broker.tws.connection import IBConnection
from patria.broker.tws.mappers import (
    from_ib_account_values,
    from_ib_chain_params,
    from_ib_contract,
    from_ib_position,
    from_ib_ticker,
    from_ib_ticker_option,
    from_ib_trade,
    to_ib_combo_legs,
    to_ib_contract,
    to_ib_order,
)
from patria.config.settings import TWSSettings
from patria.utils.errors import AmbiguousContractError, ConnectionError, OrderError

logger = logging.getLogger(__name__)


class TWSClient:
    """IB TWS API client using ib_async."""

    def __init__(self, settings: TWSSettings) -> None:
        self._conn = IBConnection(settings)

    @property
    def ib(self) -> ibasync.IB:
        return self._conn.ib

    async def connect(self) -> None:
        await self._conn.connect()

    async def disconnect(self) -> None:
        await self._conn.disconnect()

    def is_connected(self) -> bool:
        return self._conn.is_connected()

    # --- Discovery ---

    async def search_contracts(
        self,
        symbol: str,
        sec_type: str | None = None,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> list[Contract]:
        """Search for contracts matching a symbol."""
        await self._conn.ensure_connected()

        # Build a contract for qualification
        ib_contract = ibasync.Contract(
            symbol=symbol,
            secType=sec_type or "STK",
            exchange=exchange or "SMART",
            currency=currency or "",
        )

        details = await self.ib.reqContractDetailsAsync(ib_contract)
        if not details:
            return []

        return [from_ib_contract(d.contract) for d in details]

    async def qualify_contract(self, contract: Contract) -> Contract:
        """Qualify a contract — resolve to a unique match.

        Raises AmbiguousContractError if multiple matches found.
        """
        await self._conn.ensure_connected()

        ib_contract = to_ib_contract(contract)

        # If conId is specified, just qualify directly
        if ib_contract.conId:
            qualified = await self.ib.qualifyContractsAsync(ib_contract)
            if qualified:
                return from_ib_contract(qualified[0])

        # Try to get contract details for disambiguation
        details = await self.ib.reqContractDetailsAsync(ib_contract)

        if not details:
            raise AmbiguousContractError(
                message=f"No contracts found for {contract.symbol}",
                candidates=[],
            )

        if len(details) == 1:
            return from_ib_contract(details[0].contract)

        # Multiple matches — raise with candidates
        candidates = [from_ib_contract(d.contract).to_dict() for d in details]
        raise AmbiguousContractError(
            message=f"Multiple contracts match '{contract.symbol}'. "
            f"Use --conid, --exchange, or --currency to disambiguate.",
            candidates=candidates,
        )

    async def get_options_chain(
        self,
        symbol: str,
        exchange: str | None = None,
    ) -> OptionsChain:
        """Get available options chains for a symbol."""
        await self._conn.ensure_connected()

        # First qualify the underlying
        stock = ibasync.Stock(symbol=symbol, exchange=exchange or "SMART")
        qualified = await self.ib.qualifyContractsAsync(stock)
        if not qualified:
            raise AmbiguousContractError(
                message=f"Cannot find underlying: {symbol}",
                candidates=[],
            )

        chains = await self.ib.reqSecDefOptParamsAsync(
            underlyingSymbol=symbol,
            futFopExchange="",
            underlyingSecType="STK",
            underlyingConId=qualified[0].conId,
        )

        return from_ib_chain_params(symbol, chains)

    # --- Market Data ---

    async def get_quote(self, contract: Contract) -> Quote:
        """Get a market data quote for a contract."""
        await self._conn.ensure_connected()

        ib_contract = to_ib_contract(contract)
        qualified = await self.ib.qualifyContractsAsync(ib_contract)
        if not qualified:
            raise AmbiguousContractError(
                message=f"Cannot qualify contract: {contract.symbol}",
                candidates=[],
            )

        [ticker] = await self.ib.reqTickersAsync(qualified[0])
        # Allow some time for data to arrive
        await asyncio.sleep(0.5)
        ticker = self.ib.ticker(qualified[0])

        return from_ib_ticker(ticker, contract)

    async def get_option_quotes(
        self,
        contracts: list[Contract],
    ) -> list[OptionQuote]:
        """Get quotes with Greeks for multiple option contracts."""
        await self._conn.ensure_connected()

        ib_contracts = [to_ib_contract(c) for c in contracts]
        qualified = await self.ib.qualifyContractsAsync(*ib_contracts)

        tickers = await self.ib.reqTickersAsync(*qualified)
        await asyncio.sleep(1)  # Greeks need a moment

        results = []
        for i, ticker in enumerate(tickers):
            contract = contracts[i] if i < len(contracts) else None
            results.append(from_ib_ticker_option(ticker, contract))

        return results

    # --- Trading ---

    async def place_order(self, contract: Contract, order: Order) -> Trade:
        """Place an order."""
        await self._conn.ensure_connected()

        ib_contract = to_ib_contract(contract)

        # Handle combo/spread orders
        if hasattr(contract, "_combo_legs") and contract.secType == "BAG":
            ib_contract.comboLegs = to_ib_combo_legs(contract._combo_legs)  # type: ignore[attr-defined]

        qualified = await self.ib.qualifyContractsAsync(ib_contract)
        if not qualified:
            raise OrderError(
                message=f"Cannot qualify contract for order: {contract.symbol}"
            )

        ib_order = to_ib_order(order)
        trade = self.ib.placeOrder(qualified[0], ib_order)

        # Wait for initial status
        for _ in range(50):
            await asyncio.sleep(0.1)
            if trade.orderStatus.status in (
                "PendingSubmit",
                "PreSubmitted",
                "Submitted",
                "Filled",
            ):
                break

        return from_ib_trade(trade)

    async def modify_order(self, order: Order) -> Trade:
        """Modify an existing order."""
        await self._conn.ensure_connected()

        if order.orderId is None:
            raise OrderError(message="Cannot modify order without orderId")

        # Find the existing trade
        for trade in self.ib.openTrades():
            if trade.order.orderId == order.orderId:
                # Update modifiable fields
                trade.order.totalQuantity = order.totalQuantity
                trade.order.orderType = order.orderType
                trade.order.tif = order.tif
                if order.lmtPrice is not None:
                    trade.order.lmtPrice = order.lmtPrice
                if order.auxPrice is not None:
                    trade.order.auxPrice = order.auxPrice

                self.ib.placeOrder(trade.contract, trade.order)
                await asyncio.sleep(0.5)
                return from_ib_trade(trade)

        raise OrderError(message=f"Order {order.orderId} not found in open orders")

    async def cancel_order(self, order_id: int) -> None:
        """Cancel an order by ID."""
        await self._conn.ensure_connected()

        for trade in self.ib.openTrades():
            if trade.order.orderId == order_id:
                self.ib.cancelOrder(trade.order)
                await asyncio.sleep(0.5)
                return

        raise OrderError(message=f"Order {order_id} not found in open orders")

    async def cancel_all_orders(self) -> None:
        """Cancel all open orders."""
        await self._conn.ensure_connected()
        self.ib.reqGlobalCancel()
        await asyncio.sleep(1)

    async def get_open_orders(self) -> list[Trade]:
        """Get all open orders."""
        await self._conn.ensure_connected()
        trades = self.ib.openTrades()
        return [from_ib_trade(t) for t in trades]

    async def get_order_status(self, order_id: int) -> Trade:
        """Get status of a specific order."""
        await self._conn.ensure_connected()

        for trade in self.ib.trades():
            if trade.order.orderId == order_id:
                return from_ib_trade(trade)

        raise OrderError(message=f"Order {order_id} not found")

    # --- Account ---

    async def get_positions(self) -> list[Position]:
        """Get all portfolio positions."""
        await self._conn.ensure_connected()
        positions = self.ib.positions()
        return [from_ib_position(p) for p in positions]

    async def get_account_summary(self) -> AccountSummary:
        """Get account summary."""
        await self._conn.ensure_connected()
        values = self.ib.accountSummary()
        if not values:
            # Request fresh data
            self.ib.reqAccountSummary()
            await asyncio.sleep(1)
            values = self.ib.accountSummary()
        return from_ib_account_values(values)

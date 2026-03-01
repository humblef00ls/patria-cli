"""BrokerClient Protocol — abstract interface for broker implementations."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from patria.broker.types import (
    AccountSummary,
    Contract,
    OptionsChain,
    OptionQuote,
    Order,
    Position,
    Quote,
    Trade,
)


@runtime_checkable
class BrokerClient(Protocol):
    """Protocol for broker client implementations.

    All methods are async. Implementations must handle connection lifecycle.
    """

    # Connection
    async def connect(self) -> None: ...
    async def disconnect(self) -> None: ...
    def is_connected(self) -> bool: ...

    # Discovery
    async def search_contracts(
        self,
        symbol: str,
        sec_type: str | None = None,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> list[Contract]: ...

    async def qualify_contract(self, contract: Contract) -> Contract: ...

    async def get_options_chain(
        self,
        symbol: str,
        exchange: str | None = None,
    ) -> OptionsChain: ...

    # Market data
    async def get_quote(self, contract: Contract) -> Quote: ...

    async def get_option_quotes(
        self,
        contracts: list[Contract],
    ) -> list[OptionQuote]: ...

    # Trading
    async def place_order(self, contract: Contract, order: Order) -> Trade: ...
    async def modify_order(self, order: Order) -> Trade: ...
    async def cancel_order(self, order_id: int) -> None: ...
    async def cancel_all_orders(self) -> None: ...
    async def get_open_orders(self) -> list[Trade]: ...
    async def get_order_status(self, order_id: int) -> Trade: ...

    # Account
    async def get_positions(self) -> list[Position]: ...
    async def get_account_summary(self) -> AccountSummary: ...

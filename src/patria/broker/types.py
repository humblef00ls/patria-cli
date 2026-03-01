"""Broker data types — frozen dataclasses with JSON serialization."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Contract:
    """A tradeable contract (stock, future, forex, etc.)."""

    conId: int = 0
    symbol: str = ""
    secType: str = "STK"
    exchange: str = "SMART"
    primaryExchange: str = ""
    currency: str = "USD"
    localSymbol: str = ""
    tradingClass: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v}


@dataclass(frozen=True)
class OptionsContract(Contract):
    """An options contract with strike, expiry, and right."""

    lastTradeDateOrContractMonth: str = ""
    strike: float = 0.0
    right: str = ""  # "C" or "P"
    multiplier: str = "100"

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v}


@dataclass(frozen=True)
class OptionsChainParams:
    """Options chain parameters for a single exchange/trading class."""

    exchange: str
    underlyingConId: int
    tradingClass: str
    expirations: tuple[str, ...] = ()
    strikes: tuple[float, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OptionsChain:
    """Full options chain for a symbol across exchanges."""

    symbol: str
    chains: list[OptionsChainParams] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"symbol": self.symbol, "chains": [c.to_dict() for c in self.chains]}


@dataclass(frozen=True)
class ComboLeg:
    """A leg in a combo/spread order."""

    conId: int
    ratio: int = 1
    action: str = "BUY"
    exchange: str = "SMART"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Order:
    """An order to be placed."""

    action: str  # "BUY" or "SELL"
    totalQuantity: float
    orderType: str = "MKT"  # "MKT", "LMT", "STP", "STP LMT"
    lmtPrice: float | None = None
    auxPrice: float | None = None  # stop price
    tif: str = "DAY"  # "DAY", "GTC", "IOC", "GTD"
    outsideRth: bool = False
    orderId: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass(frozen=True)
class OrderStatus:
    """Status of a placed order."""

    orderId: int
    status: str  # "PendingSubmit", "Submitted", "Filled", "Cancelled", "Inactive"
    filled: float = 0.0
    remaining: float = 0.0
    avgFillPrice: float = 0.0
    lastFillPrice: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Execution:
    """Execution details for a fill."""

    execId: str = ""
    time: str = ""
    side: str = ""
    shares: float = 0.0
    price: float = 0.0
    commission: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Fill:
    """A single fill on an order."""

    orderId: int = 0
    contract: Contract = field(default_factory=Contract)
    execution: Execution = field(default_factory=Execution)
    commission: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "orderId": self.orderId,
            "contract": self.contract.to_dict(),
            "execution": self.execution.to_dict(),
            "commission": self.commission,
        }


@dataclass(frozen=True)
class Trade:
    """A trade: contract + order + status + fills."""

    contract: Contract = field(default_factory=Contract)
    order: Order = field(default_factory=lambda: Order(action="BUY", totalQuantity=0))
    orderStatus: OrderStatus = field(default_factory=lambda: OrderStatus(orderId=0, status=""))
    fills: list[Fill] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract": self.contract.to_dict(),
            "order": self.order.to_dict(),
            "orderStatus": self.orderStatus.to_dict(),
            "fills": [f.to_dict() for f in self.fills],
        }


@dataclass(frozen=True)
class Quote:
    """Market data quote."""

    contract: Contract = field(default_factory=Contract)
    bid: float | None = None
    ask: float | None = None
    last: float | None = None
    volume: int | None = None
    high: float | None = None
    low: float | None = None
    close: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract": self.contract.to_dict(),
            "bid": self.bid,
            "ask": self.ask,
            "last": self.last,
            "volume": self.volume,
            "high": self.high,
            "low": self.low,
            "close": self.close,
        }


@dataclass(frozen=True)
class OptionGreeks:
    """Option Greeks."""

    delta: float | None = None
    gamma: float | None = None
    theta: float | None = None
    vega: float | None = None
    impliedVol: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OptionQuote(Quote):
    """Option quote with Greeks."""

    greeks: OptionGreeks = field(default_factory=OptionGreeks)

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base["greeks"] = self.greeks.to_dict()
        return base


@dataclass(frozen=True)
class Position:
    """A portfolio position."""

    contract: Contract = field(default_factory=Contract)
    quantity: float = 0.0
    avgCost: float = 0.0
    marketPrice: float = 0.0
    marketValue: float = 0.0
    unrealizedPnL: float = 0.0
    realizedPnL: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract": self.contract.to_dict(),
            "quantity": self.quantity,
            "avgCost": self.avgCost,
            "marketPrice": self.marketPrice,
            "marketValue": self.marketValue,
            "unrealizedPnL": self.unrealizedPnL,
            "realizedPnL": self.realizedPnL,
        }


@dataclass(frozen=True)
class AccountSummary:
    """Account summary data."""

    accountId: str = ""
    netLiquidation: float = 0.0
    totalCashValue: float = 0.0
    buyingPower: float = 0.0
    grossPositionValue: float = 0.0
    maintMarginReq: float = 0.0
    initMarginReq: float = 0.0
    unrealizedPnL: float = 0.0
    realizedPnL: float = 0.0
    currency: str = "USD"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

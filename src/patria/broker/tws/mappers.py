"""Map between ib_async objects and broker.types."""

from __future__ import annotations

import math
from typing import Any

import ib_async as ibasync

from patria.broker.types import (
    AccountSummary,
    Contract,
    ComboLeg,
    Execution,
    Fill,
    OptionGreeks,
    OptionQuote,
    OptionsChain,
    OptionsChainParams,
    OptionsContract,
    Order,
    OrderStatus,
    Position,
    Quote,
    Trade,
)


# --- To IB ---

def to_ib_contract(contract: Contract) -> ibasync.Contract:
    """Convert a broker Contract to an ib_async Contract."""
    if isinstance(contract, OptionsContract):
        return ibasync.Option(
            symbol=contract.symbol,
            lastTradeDateOrContractMonth=contract.lastTradeDateOrContractMonth,
            strike=contract.strike,
            right=contract.right,
            exchange=contract.exchange,
            currency=contract.currency,
            multiplier=contract.multiplier,
            conId=contract.conId if contract.conId else 0,
        )
    elif contract.secType == "BAG":
        return ibasync.Contract(
            symbol=contract.symbol,
            secType="BAG",
            exchange=contract.exchange,
            currency=contract.currency,
        )
    else:
        c = ibasync.Stock(
            symbol=contract.symbol,
            exchange=contract.exchange,
            currency=contract.currency,
        )
        if contract.conId:
            c.conId = contract.conId
        if contract.primaryExchange:
            c.primaryExchange = contract.primaryExchange
        return c


def to_ib_order(order: Order) -> ibasync.Order:
    """Convert a broker Order to an ib_async Order."""
    ib_order = ibasync.Order(
        action=order.action,
        totalQuantity=order.totalQuantity,
        orderType=order.orderType,
        tif=order.tif,
        outsideRth=order.outsideRth,
    )
    if order.lmtPrice is not None:
        ib_order.lmtPrice = order.lmtPrice
    if order.auxPrice is not None:
        ib_order.auxPrice = order.auxPrice
    if order.orderId is not None:
        ib_order.orderId = order.orderId
    return ib_order


def to_ib_combo_legs(legs: list[ComboLeg]) -> list[ibasync.ComboLeg]:
    """Convert broker ComboLegs to ib_async ComboLegs."""
    return [
        ibasync.ComboLeg(
            conId=leg.conId,
            ratio=leg.ratio,
            action=leg.action,
            exchange=leg.exchange,
        )
        for leg in legs
    ]


# --- From IB ---

def from_ib_contract(c: ibasync.Contract) -> Contract:
    """Convert an ib_async Contract to a broker Contract."""
    if c.secType == "OPT":
        return OptionsContract(
            conId=c.conId or 0,
            symbol=c.symbol or "",
            secType=c.secType or "OPT",
            exchange=c.exchange or "",
            primaryExchange=getattr(c, "primaryExchange", "") or "",
            currency=c.currency or "",
            localSymbol=getattr(c, "localSymbol", "") or "",
            tradingClass=getattr(c, "tradingClass", "") or "",
            lastTradeDateOrContractMonth=getattr(c, "lastTradeDateOrContractMonth", "") or "",
            strike=getattr(c, "strike", 0.0) or 0.0,
            right=getattr(c, "right", "") or "",
            multiplier=str(getattr(c, "multiplier", "100") or "100"),
        )
    return Contract(
        conId=c.conId or 0,
        symbol=c.symbol or "",
        secType=c.secType or "STK",
        exchange=c.exchange or "",
        primaryExchange=getattr(c, "primaryExchange", "") or "",
        currency=c.currency or "",
        localSymbol=getattr(c, "localSymbol", "") or "",
        tradingClass=getattr(c, "tradingClass", "") or "",
    )


def from_ib_trade(t: ibasync.Trade) -> Trade:
    """Convert an ib_async Trade to a broker Trade."""
    return Trade(
        contract=from_ib_contract(t.contract),
        order=Order(
            action=t.order.action,
            totalQuantity=t.order.totalQuantity,
            orderType=t.order.orderType,
            lmtPrice=t.order.lmtPrice if t.order.lmtPrice else None,
            auxPrice=t.order.auxPrice if t.order.auxPrice else None,
            tif=t.order.tif,
            outsideRth=t.order.outsideRth,
            orderId=t.order.orderId,
        ),
        orderStatus=OrderStatus(
            orderId=t.order.orderId,
            status=t.orderStatus.status,
            filled=t.orderStatus.filled,
            remaining=t.orderStatus.remaining,
            avgFillPrice=t.orderStatus.avgFillPrice,
            lastFillPrice=t.orderStatus.lastFillPrice,
        ),
        fills=[
            Fill(
                orderId=t.order.orderId,
                contract=from_ib_contract(f.contract),
                execution=Execution(
                    execId=f.execution.execId,
                    time=str(f.execution.time),
                    side=f.execution.side,
                    shares=f.execution.shares,
                    price=f.execution.price,
                    commission=f.commissionReport.commission if f.commissionReport else 0.0,
                ),
                commission=f.commissionReport.commission if f.commissionReport else 0.0,
            )
            for f in t.fills
        ],
    )


def _nan_to_none(val: Any) -> float | None:
    """Convert NaN/None to None."""
    if val is None:
        return None
    try:
        if math.isnan(val):
            return None
    except TypeError:
        return None
    return float(val)


def from_ib_ticker(ticker: ibasync.Ticker, contract: Contract | None = None) -> Quote:
    """Convert an ib_async Ticker to a Quote."""
    c = contract or from_ib_contract(ticker.contract)
    return Quote(
        contract=c,
        bid=_nan_to_none(ticker.bid),
        ask=_nan_to_none(ticker.ask),
        last=_nan_to_none(ticker.last),
        volume=int(ticker.volume) if ticker.volume and not math.isnan(ticker.volume) else None,
        high=_nan_to_none(ticker.high),
        low=_nan_to_none(ticker.low),
        close=_nan_to_none(ticker.close),
    )


def from_ib_ticker_option(ticker: ibasync.Ticker, contract: Contract | None = None) -> OptionQuote:
    """Convert an ib_async Ticker to an OptionQuote with Greeks."""
    c = contract or from_ib_contract(ticker.contract)
    greeks = OptionGreeks()
    if ticker.modelGreeks:
        greeks = OptionGreeks(
            delta=_nan_to_none(ticker.modelGreeks.delta),
            gamma=_nan_to_none(ticker.modelGreeks.gamma),
            theta=_nan_to_none(ticker.modelGreeks.theta),
            vega=_nan_to_none(ticker.modelGreeks.vega),
            impliedVol=_nan_to_none(ticker.modelGreeks.impliedVol),
        )
    return OptionQuote(
        contract=c,
        bid=_nan_to_none(ticker.bid),
        ask=_nan_to_none(ticker.ask),
        last=_nan_to_none(ticker.last),
        volume=int(ticker.volume) if ticker.volume and not math.isnan(ticker.volume) else None,
        high=_nan_to_none(ticker.high),
        low=_nan_to_none(ticker.low),
        close=_nan_to_none(ticker.close),
        greeks=greeks,
    )


def from_ib_position(p: ibasync.Position) -> Position:
    """Convert an ib_async Position to a broker Position."""
    return Position(
        contract=from_ib_contract(p.contract),
        quantity=p.position,
        avgCost=p.avgCost,
    )


def from_ib_account_values(values: list[ibasync.AccountValue]) -> AccountSummary:
    """Convert ib_async AccountValues to an AccountSummary."""
    mapping: dict[str, float] = {}
    account_id = ""
    currency = "USD"

    for v in values:
        if v.currency in ("USD", "BASE"):
            if v.tag == "NetLiquidation":
                mapping["netLiquidation"] = float(v.value)
            elif v.tag == "TotalCashValue":
                mapping["totalCashValue"] = float(v.value)
            elif v.tag == "BuyingPower":
                mapping["buyingPower"] = float(v.value)
            elif v.tag == "GrossPositionValue":
                mapping["grossPositionValue"] = float(v.value)
            elif v.tag == "MaintMarginReq":
                mapping["maintMarginReq"] = float(v.value)
            elif v.tag == "InitMarginReq":
                mapping["initMarginReq"] = float(v.value)
            elif v.tag == "UnrealizedPnL":
                mapping["unrealizedPnL"] = float(v.value)
            elif v.tag == "RealizedPnL":
                mapping["realizedPnL"] = float(v.value)
            account_id = v.account
            if v.currency != "BASE":
                currency = v.currency

    return AccountSummary(
        accountId=account_id,
        currency=currency,
        **mapping,
    )


def from_ib_chain_params(
    symbol: str, params_list: list[Any]
) -> OptionsChain:
    """Convert ib_async SecDefOptParams to an OptionsChain."""
    chains = []
    for p in params_list:
        chains.append(
            OptionsChainParams(
                exchange=p.exchange,
                underlyingConId=p.underlyingConId,
                tradingClass=p.tradingClass,
                expirations=tuple(sorted(p.expirations)),
                strikes=tuple(sorted(p.strikes)),
            )
        )
    return OptionsChain(symbol=symbol, chains=chains)

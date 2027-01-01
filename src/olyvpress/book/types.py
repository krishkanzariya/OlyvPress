"""Public types for the OlyvPress limit order book."""

from dataclasses import dataclass
from enum import StrEnum


class Side(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(StrEnum):
    LIMIT = "LIMIT"
    MARKET = "MARKET"


class RejectReason(StrEnum):
    DUPLICATE_ORDER_ID = "DUPLICATE_ORDER_ID"
    INVALID_ORDER_ID = "INVALID_ORDER_ID"
    INVALID_OWNER_ID = "INVALID_OWNER_ID"
    INVALID_SIDE = "INVALID_SIDE"
    INVALID_ORDER_TYPE = "INVALID_ORDER_TYPE"
    INVALID_QUANTITY = "INVALID_QUANTITY"
    INVALID_PRICE = "INVALID_PRICE"


class CancelStatus(StrEnum):
    CANCELLED = "CANCELLED"
    NOT_FOUND = "NOT_FOUND"
    INACTIVE = "INACTIVE"


class ModifyStatus(StrEnum):
    MODIFIED = "MODIFIED"
    NOT_FOUND = "NOT_FOUND"
    INACTIVE = "INACTIVE"
    REJECTED = "REJECTED"


class EventType(StrEnum):
    ORDER_ACCEPTED = "ORDER_ACCEPTED"
    ORDER_REJECTED = "ORDER_REJECTED"
    TRADE = "TRADE"
    ORDER_RESTED = "ORDER_RESTED"
    ORDER_DISCARDED = "ORDER_DISCARDED"
    ORDER_CANCELLED = "ORDER_CANCELLED"
    ORDER_MODIFIED = "ORDER_MODIFIED"
    SELF_TRADE_PREVENTED = "SELF_TRADE_PREVENTED"


@dataclass(frozen=True, slots=True)
class Trade:
    """Executed trade record; `sequence` is a 1-based per-book trade counter."""

    sequence: int
    maker_order_id: str
    taker_order_id: str
    maker_owner_id: str
    taker_owner_id: str
    price: int
    quantity: int
    taker_side: Side


@dataclass(frozen=True, slots=True)
class Order:
    order_id: str
    owner_id: str
    side: Side
    price: int
    quantity: int
    remaining_quantity: int


@dataclass(frozen=True, slots=True)
class PriceLevel:
    price: int
    quantity: int
    order_count: int


@dataclass(frozen=True, slots=True)
class MarketDataSnapshot:
    best_bid: int | None
    best_ask: int | None
    spread: int | None
    bids: tuple[PriceLevel, ...]
    asks: tuple[PriceLevel, ...]


@dataclass(frozen=True, slots=True)
class ExchangeEvent:
    """Immutable audit event.

    `sequence` is a 1-based per-book event counter, independent of `Trade.sequence`.
    """

    sequence: int
    event_type: EventType
    order_id: str
    owner_id: str | None
    side: Side | None
    price: int | None
    quantity: int | None
    trade: Trade | None
    reason: str | None


@dataclass(frozen=True, slots=True)
class SubmitResult:
    accepted: bool
    order_id: str
    trades: tuple[Trade, ...]
    resting_quantity: int
    discarded_quantity: int
    stp_cancelled_quantity: int
    reject_reason: RejectReason | None
    stp_reason: str | None


@dataclass(frozen=True, slots=True)
class ModifyResult:
    status: ModifyStatus
    order_id: str
    trades: tuple[Trade, ...]
    resting_quantity: int
    stp_cancelled_quantity: int
    reject_reason: RejectReason | None
    stp_reason: str | None


@dataclass(frozen=True, slots=True)
class CancelResult:
    status: CancelStatus
    order_id: str
    cancelled_quantity: int

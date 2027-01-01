"""Single-instrument limit order book with price-time priority."""

from collections import deque
from dataclasses import dataclass

from olyvpress.book.types import (
    CancelResult,
    CancelStatus,
    EventType,
    ExchangeEvent,
    MarketDataSnapshot,
    ModifyResult,
    ModifyStatus,
    Order,
    OrderType,
    PriceLevel,
    RejectReason,
    Side,
    SubmitResult,
    Trade,
)


@dataclass(slots=True)
class _RestingOrder:
    order_id: str
    owner_id: str
    side: Side
    price: int
    quantity: int
    remaining_quantity: int


def _is_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_valid_id(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


class OrderBook:
    """Deterministic single-instrument limit order book."""

    def __init__(self) -> None:
        self._bids: dict[int, deque[_RestingOrder]] = {}
        self._asks: dict[int, deque[_RestingOrder]] = {}
        self._active_orders: dict[str, _RestingOrder] = {}
        self._seen_ids: set[str] = set()
        self._next_trade_sequence: int = 1
        self._events: list[ExchangeEvent] = []

    def submit(
        self,
        order_id: str,
        owner_id: str,
        side: Side,
        order_type: OrderType,
        quantity: int,
        price: int | None = None,
    ) -> SubmitResult:
        """Submit a limit or market order to the book."""
        reject_reason = self._validate_submit(
            order_id=order_id,
            owner_id=owner_id,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )
        if reject_reason is not None:
            self._record_event(
                event_type=EventType.ORDER_REJECTED,
                order_id=order_id if isinstance(order_id, str) else "",
                owner_id=owner_id if isinstance(owner_id, str) else None,
                side=side if isinstance(side, Side) else None,
                price=price
                if isinstance(price, int) and not isinstance(price, bool)
                else None,
                quantity=(
                    quantity
                    if isinstance(quantity, int) and not isinstance(quantity, bool)
                    else None
                ),
                reason=reject_reason.value,
            )
            return SubmitResult(
                accepted=False,
                order_id=order_id,
                trades=(),
                resting_quantity=0,
                discarded_quantity=0,
                stp_cancelled_quantity=0,
                reject_reason=reject_reason,
                stp_reason=None,
            )

        self._seen_ids.add(order_id)
        self._record_event(
            event_type=EventType.ORDER_ACCEPTED,
            order_id=order_id,
            owner_id=owner_id,
            side=side,
            price=price,
            quantity=quantity,
        )

        trades, remaining, stp_cancelled, stp_reason = self._match(
            order_id=order_id,
            owner_id=owner_id,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )

        resting_quantity = 0
        discarded_quantity = 0

        if stp_cancelled > 0:
            self._record_event(
                event_type=EventType.SELF_TRADE_PREVENTED,
                order_id=order_id,
                owner_id=owner_id,
                side=side,
                price=price,
                quantity=stp_cancelled,
                reason=stp_reason,
            )
        elif remaining > 0:
            if order_type == OrderType.LIMIT:
                assert price is not None
                self._rest_order(
                    _RestingOrder(
                        order_id=order_id,
                        owner_id=owner_id,
                        side=side,
                        price=price,
                        quantity=quantity,
                        remaining_quantity=remaining,
                    )
                )
                resting_quantity = remaining
                self._record_event(
                    event_type=EventType.ORDER_RESTED,
                    order_id=order_id,
                    owner_id=owner_id,
                    side=side,
                    price=price,
                    quantity=resting_quantity,
                )
            else:
                discarded_quantity = remaining
                self._record_event(
                    event_type=EventType.ORDER_DISCARDED,
                    order_id=order_id,
                    owner_id=owner_id,
                    side=side,
                    price=None,
                    quantity=discarded_quantity,
                )

        return SubmitResult(
            accepted=True,
            order_id=order_id,
            trades=trades,
            resting_quantity=resting_quantity,
            discarded_quantity=discarded_quantity,
            stp_cancelled_quantity=stp_cancelled,
            reject_reason=None,
            stp_reason=stp_reason,
        )

    def modify(
        self,
        order_id: str,
        quantity: int | None = None,
        price: int | None = None,
    ) -> ModifyResult:
        """Modify an active resting limit order's quantity and/or price."""
        reject_reason = self._validate_modify(order_id, quantity, price)
        if reject_reason is not None:
            self._record_event(
                event_type=EventType.ORDER_REJECTED,
                order_id=order_id if isinstance(order_id, str) else "",
                owner_id=None,
                side=None,
                price=price
                if isinstance(price, int) and not isinstance(price, bool)
                else None,
                quantity=(
                    quantity
                    if isinstance(quantity, int) and not isinstance(quantity, bool)
                    else None
                ),
                reason=reject_reason.value,
            )
            return ModifyResult(
                status=ModifyStatus.REJECTED,
                order_id=order_id,
                trades=(),
                resting_quantity=0,
                stp_cancelled_quantity=0,
                reject_reason=reject_reason,
                stp_reason=None,
            )

        resting = self._active_orders.get(order_id)
        if resting is None:
            status = (
                ModifyStatus.INACTIVE
                if order_id in self._seen_ids
                else ModifyStatus.NOT_FOUND
            )
            return ModifyResult(
                status=status,
                order_id=order_id,
                trades=(),
                resting_quantity=0,
                stp_cancelled_quantity=0,
                reject_reason=None,
                stp_reason=None,
            )

        new_qty = quantity if quantity is not None else resting.remaining_quantity
        new_price = price if price is not None else resting.price

        self._record_event(
            event_type=EventType.ORDER_MODIFIED,
            order_id=order_id,
            owner_id=resting.owner_id,
            side=resting.side,
            price=new_price,
            quantity=new_qty,
        )

        # Reduce-only at unchanged price keeps FIFO time priority
        if new_price == resting.price and new_qty <= resting.remaining_quantity:
            resting.quantity = new_qty
            resting.remaining_quantity = new_qty
            return ModifyResult(
                status=ModifyStatus.MODIFIED,
                order_id=order_id,
                trades=(),
                resting_quantity=new_qty,
                stp_cancelled_quantity=0,
                reject_reason=None,
                stp_reason=None,
            )

        # Price change or quantity increase loses priority and re-matches
        self._remove_resting_order(resting)
        trades, remaining, stp_cancelled, stp_reason = self._match(
            order_id=resting.order_id,
            owner_id=resting.owner_id,
            side=resting.side,
            order_type=OrderType.LIMIT,
            quantity=new_qty,
            price=new_price,
        )

        resting_quantity = 0
        if stp_cancelled > 0:
            self._record_event(
                event_type=EventType.SELF_TRADE_PREVENTED,
                order_id=resting.order_id,
                owner_id=resting.owner_id,
                side=resting.side,
                price=new_price,
                quantity=stp_cancelled,
                reason=stp_reason,
            )
        elif remaining > 0:
            self._rest_order(
                _RestingOrder(
                    order_id=resting.order_id,
                    owner_id=resting.owner_id,
                    side=resting.side,
                    price=new_price,
                    quantity=new_qty,
                    remaining_quantity=remaining,
                )
            )
            resting_quantity = remaining
            self._record_event(
                event_type=EventType.ORDER_RESTED,
                order_id=resting.order_id,
                owner_id=resting.owner_id,
                side=resting.side,
                price=new_price,
                quantity=resting_quantity,
            )

        return ModifyResult(
            status=ModifyStatus.MODIFIED,
            order_id=order_id,
            trades=trades,
            resting_quantity=resting_quantity,
            stp_cancelled_quantity=stp_cancelled,
            reject_reason=None,
            stp_reason=stp_reason,
        )

    def cancel(self, order_id: str) -> CancelResult:
        """Cancel an active resting order by ID."""
        resting_order = self._active_orders.get(order_id)
        if resting_order is None:
            status = (
                CancelStatus.INACTIVE
                if order_id in self._seen_ids
                else CancelStatus.NOT_FOUND
            )
            return CancelResult(
                status=status,
                order_id=order_id,
                cancelled_quantity=0,
            )

        self._remove_resting_order(resting_order)
        self._record_event(
            event_type=EventType.ORDER_CANCELLED,
            order_id=order_id,
            owner_id=resting_order.owner_id,
            side=resting_order.side,
            price=resting_order.price,
            quantity=resting_order.remaining_quantity,
        )
        return CancelResult(
            status=CancelStatus.CANCELLED,
            order_id=order_id,
            cancelled_quantity=resting_order.remaining_quantity,
        )

    def best_bid(self) -> int | None:
        """Return the highest resting bid price, or None if no bids exist."""
        return max(self._bids) if self._bids else None

    def best_ask(self) -> int | None:
        """Return the lowest resting ask price, or None if no asks exist."""
        return min(self._asks) if self._asks else None

    def bids(self) -> tuple[PriceLevel, ...]:
        """Return bid price levels sorted from highest to lowest price."""
        return tuple(
            PriceLevel(
                price=price,
                quantity=sum(o.remaining_quantity for o in self._bids[price]),
                order_count=len(self._bids[price]),
            )
            for price in sorted(self._bids, reverse=True)
        )

    def asks(self) -> tuple[PriceLevel, ...]:
        """Return ask price levels sorted from lowest to highest price."""
        return tuple(
            PriceLevel(
                price=price,
                quantity=sum(o.remaining_quantity for o in self._asks[price]),
                order_count=len(self._asks[price]),
            )
            for price in sorted(self._asks)
        )

    def market_data(self) -> MarketDataSnapshot:
        """Return a frozen L1/L2 market data snapshot."""
        bids = self.bids()
        asks = self.asks()
        best_bid = bids[0].price if bids else None
        best_ask = asks[0].price if asks else None
        spread = (
            best_ask - best_bid
            if best_bid is not None and best_ask is not None
            else None
        )
        return MarketDataSnapshot(
            best_bid=best_bid,
            best_ask=best_ask,
            spread=spread,
            bids=bids,
            asks=asks,
        )

    def get_order(self, order_id: str) -> Order | None:
        """Return a frozen snapshot of an active resting order, or None."""
        resting = self._active_orders.get(order_id)
        if resting is None:
            return None
        return Order(
            order_id=resting.order_id,
            owner_id=resting.owner_id,
            side=resting.side,
            price=resting.price,
            quantity=resting.quantity,
            remaining_quantity=resting.remaining_quantity,
        )

    def events(self) -> tuple[ExchangeEvent, ...]:
        """Return the immutable ordered event log for this book."""
        return tuple(self._events)

    def _match(
        self,
        order_id: str,
        owner_id: str,
        side: Side,
        order_type: OrderType,
        quantity: int,
        price: int | None,
    ) -> tuple[tuple[Trade, ...], int, int, str | None]:
        trades: list[Trade] = []
        remaining = quantity
        stp_cancelled = 0
        stp_reason: str | None = None
        opposite_book = self._asks if side == Side.BUY else self._bids

        while remaining > 0 and opposite_book:
            best_price = min(opposite_book) if side == Side.BUY else max(opposite_book)
            if order_type == OrderType.LIMIT:
                assert price is not None
                if side == Side.BUY and best_price > price:
                    break
                if side == Side.SELL and best_price < price:
                    break

            level_queue = opposite_book[best_price]
            while remaining > 0 and level_queue:
                maker = level_queue[0]
                if maker.owner_id == owner_id:
                    stp_cancelled = remaining
                    stp_reason = (
                        f"Self-trade prevented against resting order {maker.order_id}"
                    )
                    remaining = 0
                    break

                fill_qty = min(remaining, maker.remaining_quantity)
                trade = Trade(
                    sequence=self._next_trade_sequence,
                    maker_order_id=maker.order_id,
                    taker_order_id=order_id,
                    maker_owner_id=maker.owner_id,
                    taker_owner_id=owner_id,
                    price=maker.price,
                    quantity=fill_qty,
                    taker_side=side,
                )
                self._next_trade_sequence += 1
                trades.append(trade)
                self._record_event(
                    event_type=EventType.TRADE,
                    order_id=order_id,
                    owner_id=owner_id,
                    side=side,
                    price=trade.price,
                    quantity=trade.quantity,
                    trade=trade,
                )
                remaining -= fill_qty
                maker.remaining_quantity -= fill_qty

                if maker.remaining_quantity == 0:
                    level_queue.popleft()
                    del self._active_orders[maker.order_id]

            if not level_queue:
                del opposite_book[best_price]

            if stp_cancelled > 0:
                break

        return tuple(trades), remaining, stp_cancelled, stp_reason

    def _rest_order(self, resting_order: _RestingOrder) -> None:
        same_book = self._bids if resting_order.side == Side.BUY else self._asks
        if resting_order.price not in same_book:
            same_book[resting_order.price] = deque()
        same_book[resting_order.price].append(resting_order)
        self._active_orders[resting_order.order_id] = resting_order

    def _remove_resting_order(self, resting_order: _RestingOrder) -> None:
        del self._active_orders[resting_order.order_id]
        book = self._bids if resting_order.side == Side.BUY else self._asks
        level_queue = book[resting_order.price]
        level_queue.remove(resting_order)
        if not level_queue:
            del book[resting_order.price]

    def _record_event(
        self,
        event_type: EventType,
        order_id: str,
        owner_id: str | None,
        side: Side | None,
        price: int | None,
        quantity: int | None,
        trade: Trade | None = None,
        reason: str | None = None,
    ) -> None:
        self._events.append(
            ExchangeEvent(
                sequence=len(self._events) + 1,
                event_type=event_type,
                order_id=order_id,
                owner_id=owner_id,
                side=side,
                price=price,
                quantity=quantity,
                trade=trade,
                reason=reason,
            )
        )

    def _validate_submit(
        self,
        order_id: object,
        owner_id: object,
        side: object,
        order_type: object,
        quantity: object,
        price: object,
    ) -> RejectReason | None:
        if not _is_valid_id(order_id):
            return RejectReason.INVALID_ORDER_ID
        if not _is_valid_id(owner_id):
            return RejectReason.INVALID_OWNER_ID
        assert isinstance(order_id, str)
        if order_id in self._seen_ids:
            return RejectReason.DUPLICATE_ORDER_ID
        if not isinstance(side, Side):
            return RejectReason.INVALID_SIDE
        if not isinstance(order_type, OrderType):
            return RejectReason.INVALID_ORDER_TYPE
        if not _is_positive_int(quantity):
            return RejectReason.INVALID_QUANTITY
        if order_type == OrderType.LIMIT:
            if not _is_positive_int(price):
                return RejectReason.INVALID_PRICE
        elif price is not None:
            return RejectReason.INVALID_PRICE
        return None

    def _validate_modify(
        self,
        order_id: object,
        quantity: object,
        price: object,
    ) -> RejectReason | None:
        if not _is_valid_id(order_id):
            return RejectReason.INVALID_ORDER_ID
        if quantity is None and price is None:
            return RejectReason.INVALID_QUANTITY
        if quantity is not None and not _is_positive_int(quantity):
            return RejectReason.INVALID_QUANTITY
        if price is not None and not _is_positive_int(price):
            return RejectReason.INVALID_PRICE
        return None

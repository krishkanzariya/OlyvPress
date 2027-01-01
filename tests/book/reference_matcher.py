"""Simple slow list-based reference matcher for differential testing."""

from dataclasses import dataclass

from olyvpress.book import (
    CancelResult,
    CancelStatus,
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


@dataclass
class _RefOrder:
    order_id: str
    owner_id: str
    side: Side
    price: int
    quantity: int
    remaining_quantity: int
    arrival_seq: int


def _is_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class ReferenceMatcher:
    """Slow, straightforward O(N log N) matcher used as a test oracle."""

    def __init__(self) -> None:
        self._orders: list[_RefOrder] = []
        self._seen_ids: set[str] = set()
        self._next_trade_seq: int = 1
        self._next_arrival_seq: int = 1

    def submit(
        self,
        order_id: str,
        owner_id: str,
        side: Side,
        order_type: OrderType,
        quantity: int,
        price: int | None = None,
    ) -> SubmitResult:
        if not isinstance(order_id, str) or order_id.strip() == "":
            return SubmitResult(
                False, order_id, (), 0, 0, 0, RejectReason.INVALID_ORDER_ID, None
            )
        if not isinstance(owner_id, str) or owner_id.strip() == "":
            return SubmitResult(
                False, order_id, (), 0, 0, 0, RejectReason.INVALID_OWNER_ID, None
            )
        if order_id in self._seen_ids:
            return SubmitResult(
                False, order_id, (), 0, 0, 0, RejectReason.DUPLICATE_ORDER_ID, None
            )
        if not isinstance(side, Side):
            return SubmitResult(
                False, order_id, (), 0, 0, 0, RejectReason.INVALID_SIDE, None
            )
        if not isinstance(order_type, OrderType):
            return SubmitResult(
                False, order_id, (), 0, 0, 0, RejectReason.INVALID_ORDER_TYPE, None
            )
        if not _is_positive_int(quantity):
            return SubmitResult(
                False, order_id, (), 0, 0, 0, RejectReason.INVALID_QUANTITY, None
            )
        if order_type == OrderType.LIMIT:
            if not _is_positive_int(price):
                return SubmitResult(
                    False, order_id, (), 0, 0, 0, RejectReason.INVALID_PRICE, None
                )
        elif price is not None:
            return SubmitResult(
                False, order_id, (), 0, 0, 0, RejectReason.INVALID_PRICE, None
            )

        self._seen_ids.add(order_id)
        trades, remaining, stp_cancelled, stp_reason = self._match(
            order_id=order_id,
            owner_id=owner_id,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )

        resting_qty = 0
        discarded_qty = 0
        if remaining > 0 and stp_cancelled == 0:
            if order_type == OrderType.LIMIT:
                assert price is not None
                self._orders.append(
                    _RefOrder(
                        order_id=order_id,
                        owner_id=owner_id,
                        side=side,
                        price=price,
                        quantity=quantity,
                        remaining_quantity=remaining,
                        arrival_seq=self._next_arrival_seq,
                    )
                )
                self._next_arrival_seq += 1
                resting_qty = remaining
            else:
                discarded_qty = remaining

        return SubmitResult(
            accepted=True,
            order_id=order_id,
            trades=trades,
            resting_quantity=resting_qty,
            discarded_quantity=discarded_qty,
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
        if not isinstance(order_id, str) or order_id.strip() == "":
            return ModifyResult(
                ModifyStatus.REJECTED,
                order_id,
                (),
                0,
                0,
                RejectReason.INVALID_ORDER_ID,
                None,
            )
        if quantity is None and price is None:
            return ModifyResult(
                ModifyStatus.REJECTED,
                order_id,
                (),
                0,
                0,
                RejectReason.INVALID_QUANTITY,
                None,
            )
        if quantity is not None and not _is_positive_int(quantity):
            return ModifyResult(
                ModifyStatus.REJECTED,
                order_id,
                (),
                0,
                0,
                RejectReason.INVALID_QUANTITY,
                None,
            )
        if price is not None and not _is_positive_int(price):
            return ModifyResult(
                ModifyStatus.REJECTED,
                order_id,
                (),
                0,
                0,
                RejectReason.INVALID_PRICE,
                None,
            )

        target = next((o for o in self._orders if o.order_id == order_id), None)
        if target is None:
            status = (
                ModifyStatus.INACTIVE
                if order_id in self._seen_ids
                else ModifyStatus.NOT_FOUND
            )
            return ModifyResult(status, order_id, (), 0, 0, None, None)

        new_qty = quantity if quantity is not None else target.remaining_quantity
        new_price = price if price is not None else target.price

        # Reduce-only at same price keeps FIFO priority
        if new_price == target.price and new_qty <= target.remaining_quantity:
            target.quantity = new_qty
            target.remaining_quantity = new_qty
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
        self._orders.remove(target)
        trades, remaining, stp_cancelled, stp_reason = self._match(
            order_id=target.order_id,
            owner_id=target.owner_id,
            side=target.side,
            order_type=OrderType.LIMIT,
            quantity=new_qty,
            price=new_price,
        )
        resting_qty = 0
        if remaining > 0 and stp_cancelled == 0:
            self._orders.append(
                _RefOrder(
                    order_id=target.order_id,
                    owner_id=target.owner_id,
                    side=target.side,
                    price=new_price,
                    quantity=new_qty,
                    remaining_quantity=remaining,
                    arrival_seq=self._next_arrival_seq,
                )
            )
            self._next_arrival_seq += 1
            resting_qty = remaining

        return ModifyResult(
            status=ModifyStatus.MODIFIED,
            order_id=order_id,
            trades=trades,
            resting_quantity=resting_qty,
            stp_cancelled_quantity=stp_cancelled,
            reject_reason=None,
            stp_reason=stp_reason,
        )

    def cancel(self, order_id: str) -> CancelResult:
        target = next((o for o in self._orders if o.order_id == order_id), None)
        if target is None:
            status = (
                CancelStatus.INACTIVE
                if order_id in self._seen_ids
                else CancelStatus.NOT_FOUND
            )
            return CancelResult(status=status, order_id=order_id, cancelled_quantity=0)
        self._orders.remove(target)
        return CancelResult(
            status=CancelStatus.CANCELLED,
            order_id=order_id,
            cancelled_quantity=target.remaining_quantity,
        )

    def get_order(self, order_id: str) -> Order | None:
        target = next((o for o in self._orders if o.order_id == order_id), None)
        if target is None:
            return None
        return Order(
            order_id=target.order_id,
            owner_id=target.owner_id,
            side=target.side,
            price=target.price,
            quantity=target.quantity,
            remaining_quantity=target.remaining_quantity,
        )

    def market_data(self) -> MarketDataSnapshot:
        bid_levels: dict[int, list[_RefOrder]] = {}
        ask_levels: dict[int, list[_RefOrder]] = {}
        for o in self._orders:
            target = bid_levels if o.side == Side.BUY else ask_levels
            target.setdefault(o.price, []).append(o)

        bids = tuple(
            PriceLevel(
                price=p,
                quantity=sum(o.remaining_quantity for o in bid_levels[p]),
                order_count=len(bid_levels[p]),
            )
            for p in sorted(bid_levels, reverse=True)
        )
        asks = tuple(
            PriceLevel(
                price=p,
                quantity=sum(o.remaining_quantity for o in ask_levels[p]),
                order_count=len(ask_levels[p]),
            )
            for p in sorted(ask_levels)
        )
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

    def _match(
        self,
        order_id: str,
        owner_id: str,
        side: Side,
        order_type: OrderType,
        quantity: int,
        price: int | None,
    ) -> tuple[tuple[Trade, ...], int, int, str | None]:
        opposite_side = Side.SELL if side == Side.BUY else Side.BUY
        candidates = [o for o in self._orders if o.side == opposite_side]
        if side == Side.BUY:
            candidates.sort(key=lambda o: (o.price, o.arrival_seq))
        else:
            candidates.sort(key=lambda o: (-o.price, o.arrival_seq))

        trades: list[Trade] = []
        remaining = quantity
        stp_cancelled = 0
        stp_reason: str | None = None

        for maker in candidates:
            if remaining == 0:
                break
            if order_type == OrderType.LIMIT:
                assert price is not None
                if side == Side.BUY and maker.price > price:
                    break
                if side == Side.SELL and maker.price < price:
                    break
            if maker.owner_id == owner_id:
                stp_cancelled = remaining
                stp_reason = (
                    f"Self-trade prevented against resting order {maker.order_id}"
                )
                remaining = 0
                break

            fill_qty = min(remaining, maker.remaining_quantity)
            trades.append(
                Trade(
                    sequence=self._next_trade_seq,
                    maker_order_id=maker.order_id,
                    taker_order_id=order_id,
                    maker_owner_id=maker.owner_id,
                    taker_owner_id=owner_id,
                    price=maker.price,
                    quantity=fill_qty,
                    taker_side=side,
                )
            )
            self._next_trade_seq += 1
            remaining -= fill_qty
            maker.remaining_quantity -= fill_qty
            if maker.remaining_quantity == 0:
                self._orders.remove(maker)

        return tuple(trades), remaining, stp_cancelled, stp_reason

from typing import Any

from olyvpress.book import (
    CancelResult,
    CancelStatus,
    EventType,
    MarketDataSnapshot,
    ModifyResult,
    ModifyStatus,
    Order,
    OrderBook,
    OrderType,
    PriceLevel,
    RejectReason,
    Side,
    SubmitResult,
    Trade,
)


def _snapshot(book: OrderBook) -> MarketDataSnapshot:
    return book.market_data()


def test_empty_book() -> None:
    book = OrderBook()
    assert book.best_bid() is None
    assert book.best_ask() is None
    assert book.bids() == ()
    assert book.asks() == ()
    assert book.get_order("missing") is None
    assert book.events() == ()
    assert book.market_data() == MarketDataSnapshot(
        best_bid=None, best_ask=None, spread=None, bids=(), asks=()
    )


def test_fifo_at_one_price() -> None:
    book = OrderBook()

    r1 = book.submit("b1", "a1", Side.BUY, OrderType.LIMIT, quantity=10, price=100)
    r2 = book.submit("b2", "a2", Side.BUY, OrderType.LIMIT, quantity=5, price=100)
    r3 = book.submit("b3", "a3", Side.BUY, OrderType.LIMIT, quantity=7, price=100)

    assert r1 == SubmitResult(
        accepted=True,
        order_id="b1",
        trades=(),
        resting_quantity=10,
        discarded_quantity=0,
        stp_cancelled_quantity=0,
        reject_reason=None,
        stp_reason=None,
    )
    assert r2.accepted and r2.resting_quantity == 5
    assert r3.accepted and r3.resting_quantity == 7
    assert book.bids() == (PriceLevel(price=100, quantity=22, order_count=3),)

    sell = book.submit("s1", "a4", Side.SELL, OrderType.LIMIT, quantity=12, price=100)
    assert sell == SubmitResult(
        accepted=True,
        order_id="s1",
        trades=(
            Trade(
                sequence=1,
                maker_order_id="b1",
                taker_order_id="s1",
                maker_owner_id="a1",
                taker_owner_id="a4",
                price=100,
                quantity=10,
                taker_side=Side.SELL,
            ),
            Trade(
                sequence=2,
                maker_order_id="b2",
                taker_order_id="s1",
                maker_owner_id="a2",
                taker_owner_id="a4",
                price=100,
                quantity=2,
                taker_side=Side.SELL,
            ),
        ),
        resting_quantity=0,
        discarded_quantity=0,
        stp_cancelled_quantity=0,
        reject_reason=None,
        stp_reason=None,
    )

    assert book.get_order("b1") is None
    assert book.get_order("b2") == Order(
        order_id="b2",
        owner_id="a2",
        side=Side.BUY,
        price=100,
        quantity=5,
        remaining_quantity=3,
    )
    assert book.get_order("b3") == Order(
        order_id="b3",
        owner_id="a3",
        side=Side.BUY,
        price=100,
        quantity=7,
        remaining_quantity=7,
    )
    assert book.bids() == (PriceLevel(price=100, quantity=10, order_count=2),)


def test_sweeping_several_price_levels_at_resting_price() -> None:
    book = OrderBook()
    book.submit("a1", "m1", Side.SELL, OrderType.LIMIT, quantity=4, price=101)
    book.submit("a2", "m2", Side.SELL, OrderType.LIMIT, quantity=6, price=102)
    book.submit("a3", "m3", Side.SELL, OrderType.LIMIT, quantity=5, price=105)

    res = book.submit("b1", "t1", Side.BUY, OrderType.LIMIT, quantity=12, price=103)
    assert res == SubmitResult(
        accepted=True,
        order_id="b1",
        trades=(
            Trade(
                sequence=1,
                maker_order_id="a1",
                taker_order_id="b1",
                maker_owner_id="m1",
                taker_owner_id="t1",
                price=101,
                quantity=4,
                taker_side=Side.BUY,
            ),
            Trade(
                sequence=2,
                maker_order_id="a2",
                taker_order_id="b1",
                maker_owner_id="m2",
                taker_owner_id="t1",
                price=102,
                quantity=6,
                taker_side=Side.BUY,
            ),
        ),
        resting_quantity=2,
        discarded_quantity=0,
        stp_cancelled_quantity=0,
        reject_reason=None,
        stp_reason=None,
    )
    assert book.market_data() == MarketDataSnapshot(
        best_bid=103,
        best_ask=105,
        spread=2,
        bids=(PriceLevel(price=103, quantity=2, order_count=1),),
        asks=(PriceLevel(price=105, quantity=5, order_count=1),),
    )


def test_sell_sweeping_multiple_bid_levels() -> None:
    book = OrderBook()
    book.submit("b1", "m1", Side.BUY, OrderType.LIMIT, quantity=3, price=105)
    book.submit("b2", "m2", Side.BUY, OrderType.LIMIT, quantity=4, price=102)
    book.submit("b3", "m3", Side.BUY, OrderType.LIMIT, quantity=5, price=99)

    res = book.submit("s1", "t1", Side.SELL, OrderType.LIMIT, quantity=9, price=100)
    assert res.trades == (
        Trade(
            sequence=1,
            maker_order_id="b1",
            taker_order_id="s1",
            maker_owner_id="m1",
            taker_owner_id="t1",
            price=105,
            quantity=3,
            taker_side=Side.SELL,
        ),
        Trade(
            sequence=2,
            maker_order_id="b2",
            taker_order_id="s1",
            maker_owner_id="m2",
            taker_owner_id="t1",
            price=102,
            quantity=4,
            taker_side=Side.SELL,
        ),
    )
    assert res.resting_quantity == 2
    assert book.best_bid() == 99
    assert book.best_ask() == 100


def test_partially_filled_resting_order_keeps_priority() -> None:
    book = OrderBook()
    book.submit("a1", "m1", Side.SELL, OrderType.LIMIT, quantity=10, price=100)
    book.submit("a2", "m2", Side.SELL, OrderType.LIMIT, quantity=10, price=100)

    b1 = book.submit("b1", "t1", Side.BUY, OrderType.LIMIT, quantity=4, price=100)
    assert len(b1.trades) == 1
    assert b1.trades[0].maker_order_id == "a1"

    b2 = book.submit("b2", "t2", Side.BUY, OrderType.LIMIT, quantity=8, price=100)
    assert b2.trades == (
        Trade(
            sequence=2,
            maker_order_id="a1",
            taker_order_id="b2",
            maker_owner_id="m1",
            taker_owner_id="t2",
            price=100,
            quantity=6,
            taker_side=Side.BUY,
        ),
        Trade(
            sequence=3,
            maker_order_id="a2",
            taker_order_id="b2",
            maker_owner_id="m2",
            taker_owner_id="t2",
            price=100,
            quantity=2,
            taker_side=Side.BUY,
        ),
    )


def test_market_order_empty_and_partial_discard() -> None:
    book = OrderBook()
    empty_res = book.submit("m1", "t1", Side.BUY, OrderType.MARKET, quantity=5)
    assert empty_res == SubmitResult(
        accepted=True,
        order_id="m1",
        trades=(),
        resting_quantity=0,
        discarded_quantity=5,
        stp_cancelled_quantity=0,
        reject_reason=None,
        stp_reason=None,
    )

    book.submit("a1", "m2", Side.SELL, OrderType.LIMIT, quantity=3, price=100)
    partial_res = book.submit("m2", "t2", Side.BUY, OrderType.MARKET, quantity=10)
    assert partial_res.accepted is True
    assert len(partial_res.trades) == 1
    assert partial_res.resting_quantity == 0
    assert partial_res.discarded_quantity == 7
    assert book.best_ask() is None


def test_cancel_active_unknown_and_inactive() -> None:
    book = OrderBook()
    book.submit("b1", "a1", Side.BUY, OrderType.LIMIT, quantity=5, price=100)
    book.submit("b2", "a2", Side.BUY, OrderType.LIMIT, quantity=8, price=100)
    book.submit("b3", "a3", Side.BUY, OrderType.LIMIT, quantity=4, price=99)

    c1 = book.cancel("b1")
    assert c1 == CancelResult(
        status=CancelStatus.CANCELLED, order_id="b1", cancelled_quantity=5
    )
    c2 = book.cancel("b2")
    assert c2 == CancelResult(
        status=CancelStatus.CANCELLED, order_id="b2", cancelled_quantity=8
    )
    assert book.best_bid() == 99

    snap = _snapshot(book)
    assert book.cancel("b2") == CancelResult(
        status=CancelStatus.INACTIVE, order_id="b2", cancelled_quantity=0
    )
    assert book.cancel("missing") == CancelResult(
        status=CancelStatus.NOT_FOUND, order_id="missing", cancelled_quantity=0
    )
    assert _snapshot(book) == snap

    book.submit("s1", "a4", Side.SELL, OrderType.LIMIT, quantity=4, price=99)
    assert book.cancel("b3") == CancelResult(
        status=CancelStatus.INACTIVE, order_id="b3", cancelled_quantity=0
    )


def test_modify_reduce_keeps_priority_and_increase_or_reprice_loses_it() -> None:
    book = OrderBook()
    book.submit("b1", "a1", Side.BUY, OrderType.LIMIT, quantity=10, price=100)
    book.submit("b2", "a2", Side.BUY, OrderType.LIMIT, quantity=10, price=100)

    # Reduce b1 quantity -> keeps priority ahead of b2
    m_red = book.modify("b1", quantity=4)
    assert m_red == ModifyResult(
        status=ModifyStatus.MODIFIED,
        order_id="b1",
        trades=(),
        resting_quantity=4,
        stp_cancelled_quantity=0,
        reject_reason=None,
        stp_reason=None,
    )
    assert book.get_order("b1") == Order(
        order_id="b1",
        owner_id="a1",
        side=Side.BUY,
        price=100,
        quantity=4,
        remaining_quantity=4,
    )

    # Increase b1 quantity -> loses priority behind b2
    m_inc = book.modify("b1", quantity=6)
    assert m_inc.status == ModifyStatus.MODIFIED
    assert m_inc.resting_quantity == 6

    s1 = book.submit("s1", "a3", Side.SELL, OrderType.LIMIT, quantity=12, price=100)
    assert [t.maker_order_id for t in s1.trades] == ["b2", "b1"]
    assert [t.quantity for t in s1.trades] == [10, 2]

    # Price change that crosses opposite side matches immediately
    book.submit("a_ask", "a4", Side.SELL, OrderType.LIMIT, quantity=3, price=102)
    m_cross = book.modify("b1", price=103)
    assert m_cross.status == ModifyStatus.MODIFIED
    assert len(m_cross.trades) == 1
    assert m_cross.trades[0].price == 102
    assert m_cross.trades[0].quantity == 3
    assert m_cross.resting_quantity == 1
    assert book.best_bid() == 103


def test_modify_rejections_not_found_and_inactive() -> None:
    book = OrderBook()
    book.submit("b1", "a1", Side.BUY, OrderType.LIMIT, quantity=5, price=100)
    snap = _snapshot(book)

    bad_cases: list[tuple[str, Any, Any, RejectReason]] = [
        ("", 3, None, RejectReason.INVALID_ORDER_ID),
        ("b1", None, None, RejectReason.INVALID_QUANTITY),
        ("b1", 0, None, RejectReason.INVALID_QUANTITY),
        ("b1", -2, None, RejectReason.INVALID_QUANTITY),
        ("b1", True, None, RejectReason.INVALID_QUANTITY),
        ("b1", None, 0, RejectReason.INVALID_PRICE),
        ("b1", None, -5, RejectReason.INVALID_PRICE),
        ("b1", None, 1.5, RejectReason.INVALID_PRICE),
    ]
    for oid, qty, px, reason in bad_cases:
        res = book.modify(oid, quantity=qty, price=px)
        assert res == ModifyResult(
            status=ModifyStatus.REJECTED,
            order_id=oid,
            trades=(),
            resting_quantity=0,
            stp_cancelled_quantity=0,
            reject_reason=reason,
            stp_reason=None,
        )
        assert _snapshot(book) == snap

    assert book.modify("unknown", quantity=2) == ModifyResult(
        status=ModifyStatus.NOT_FOUND,
        order_id="unknown",
        trades=(),
        resting_quantity=0,
        stp_cancelled_quantity=0,
        reject_reason=None,
        stp_reason=None,
    )
    book.cancel("b1")
    assert book.modify("b1", quantity=2) == ModifyResult(
        status=ModifyStatus.INACTIVE,
        order_id="b1",
        trades=(),
        resting_quantity=0,
        stp_cancelled_quantity=0,
        reject_reason=None,
        stp_reason=None,
    )


def test_self_trade_prevention_limit_market_and_modify() -> None:
    book = OrderBook()
    book.submit("a1", "other", Side.SELL, OrderType.LIMIT, quantity=3, price=100)
    book.submit("a2", "mm1", Side.SELL, OrderType.LIMIT, quantity=5, price=101)

    # Sweeps a1 (other owner), then hits a2 (same owner mm1) -> remainder cancelled
    res = book.submit("b1", "mm1", Side.BUY, OrderType.LIMIT, quantity=10, price=102)
    assert res.accepted is True
    assert len(res.trades) == 1
    assert res.trades[0].maker_order_id == "a1"
    assert res.trades[0].quantity == 3
    assert res.resting_quantity == 0
    assert res.discarded_quantity == 0
    assert res.stp_cancelled_quantity == 7
    assert res.stp_reason is not None
    # Resting order a2 is untouched
    assert book.get_order("a2") == Order(
        order_id="a2",
        owner_id="mm1",
        side=Side.SELL,
        price=101,
        quantity=5,
        remaining_quantity=5,
    )

    # Market order STP
    mkt = book.submit("m1", "mm1", Side.BUY, OrderType.MARKET, quantity=4)
    assert mkt.trades == ()
    assert mkt.discarded_quantity == 0
    assert mkt.stp_cancelled_quantity == 4
    assert mkt.stp_reason is not None
    assert book.get_order("a2") is not None

    # Modify-triggered STP
    book.submit("b_rest", "mm1", Side.BUY, OrderType.LIMIT, quantity=4, price=99)
    mod = book.modify("b_rest", price=101)
    assert mod.status == ModifyStatus.MODIFIED
    assert mod.trades == ()
    assert mod.resting_quantity == 0
    assert mod.stp_cancelled_quantity == 4
    assert mod.stp_reason is not None
    assert book.get_order("b_rest") is None
    assert book.get_order("a2") is not None


def test_rejections_and_event_log_ordering() -> None:
    book = OrderBook()
    bad_owner: Any = ""
    r_bad_owner = book.submit(
        "o1", bad_owner, Side.BUY, OrderType.LIMIT, quantity=1, price=100
    )
    assert r_bad_owner.accepted is False
    assert r_bad_owner.reject_reason == RejectReason.INVALID_OWNER_ID

    bad_side: Any = "BUY"
    r_bad_side = book.submit(
        "o1", "a1", bad_side, OrderType.LIMIT, quantity=1, price=100
    )
    assert r_bad_side.reject_reason == RejectReason.INVALID_SIDE

    bad_type: Any = "LIMIT"
    r_bad_type = book.submit("o1", "a1", Side.BUY, bad_type, quantity=1, price=100)
    assert r_bad_type.reject_reason == RejectReason.INVALID_ORDER_TYPE

    # o1 was not consumed by rejections
    r_ok = book.submit("o1", "a1", Side.BUY, OrderType.LIMIT, quantity=5, price=100)
    assert r_ok.accepted is True

    # Duplicate ID rejected
    r_dup = book.submit("o1", "a1", Side.BUY, OrderType.LIMIT, quantity=1, price=100)
    assert r_dup.reject_reason == RejectReason.DUPLICATE_ORDER_ID

    events = book.events()
    assert [e.sequence for e in events] == list(range(1, len(events) + 1))
    assert [e.event_type for e in events] == [
        EventType.ORDER_REJECTED,
        EventType.ORDER_REJECTED,
        EventType.ORDER_REJECTED,
        EventType.ORDER_ACCEPTED,
        EventType.ORDER_RESTED,
        EventType.ORDER_REJECTED,
    ]


def test_order_id_cannot_be_reused_after_terminal_states() -> None:
    book = OrderBook()

    # 1. Cancelled order ID
    book.submit("cancelled_id", "a1", Side.BUY, OrderType.LIMIT, quantity=5, price=100)
    assert book.cancel("cancelled_id").status == CancelStatus.CANCELLED

    # 2. Fully executed maker and taker order IDs
    book.submit("filled_maker", "a1", Side.SELL, OrderType.LIMIT, quantity=4, price=105)
    book.submit("filled_taker", "a2", Side.BUY, OrderType.LIMIT, quantity=4, price=105)

    # 3. Market order discarded (empty book)
    mkt = book.submit("discarded_mkt", "a2", Side.BUY, OrderType.MARKET, quantity=3)
    assert mkt.discarded_quantity == 3

    # 4. STP-cancelled incoming order ID
    book.submit("resting_mm", "mm1", Side.SELL, OrderType.LIMIT, quantity=5, price=110)
    stp = book.submit(
        "stp_taker", "mm1", Side.BUY, OrderType.LIMIT, quantity=2, price=110
    )
    assert stp.stp_cancelled_quantity == 2

    snap = _snapshot(book)
    for reused_id in (
        "cancelled_id",
        "filled_maker",
        "filled_taker",
        "discarded_mkt",
        "stp_taker",
    ):
        res = book.submit(
            reused_id, "other", Side.BUY, OrderType.LIMIT, quantity=1, price=90
        )
        assert res == SubmitResult(
            accepted=False,
            order_id=reused_id,
            trades=(),
            resting_quantity=0,
            discarded_quantity=0,
            stp_cancelled_quantity=0,
            reject_reason=RejectReason.DUPLICATE_ORDER_ID,
            stp_reason=None,
        )
        assert _snapshot(book) == snap

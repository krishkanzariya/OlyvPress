from dataclasses import dataclass

from hypothesis import given
from hypothesis import strategies as st

from olyvpress.book import (
    CancelStatus,
    ModifyStatus,
    OrderBook,
    OrderType,
    RejectReason,
    Side,
)

from .reference_matcher import ReferenceMatcher

ID_POOL = tuple(f"o{i}" for i in range(1, 9))
OWNER_POOL = ("a1", "a2", "a3")


@dataclass(frozen=True)
class LimitAction:
    order_id: str
    owner_id: str
    side: Side
    quantity: int
    price: int


@dataclass(frozen=True)
class MarketAction:
    order_id: str
    owner_id: str
    side: Side
    quantity: int


@dataclass(frozen=True)
class ModifyAction:
    order_id: str
    quantity: int | None
    price: int | None


@dataclass(frozen=True)
class CancelAction:
    order_id: str


Action = LimitAction | MarketAction | ModifyAction | CancelAction

action_strategy = st.one_of(
    st.builds(
        LimitAction,
        order_id=st.sampled_from(ID_POOL),
        owner_id=st.sampled_from(OWNER_POOL),
        side=st.sampled_from(Side),
        quantity=st.integers(min_value=1, max_value=10),
        price=st.integers(min_value=1, max_value=5),
    ),
    st.builds(
        MarketAction,
        order_id=st.sampled_from(ID_POOL),
        owner_id=st.sampled_from(OWNER_POOL),
        side=st.sampled_from(Side),
        quantity=st.integers(min_value=1, max_value=10),
    ),
    st.builds(
        ModifyAction,
        order_id=st.sampled_from(ID_POOL),
        quantity=st.one_of(st.none(), st.integers(min_value=0, max_value=10)),
        price=st.one_of(st.none(), st.integers(min_value=1, max_value=5)),
    ),
    st.builds(
        CancelAction,
        order_id=st.sampled_from(ID_POOL),
    ),
)


@given(actions=st.lists(action_strategy, min_size=1, max_size=80))
def test_differential_against_reference_and_invariants(
    actions: list[Action],
) -> None:
    book = OrderBook()
    ref = ReferenceMatcher()

    submitted: dict[str, int] = {}
    filled: dict[str, int] = {}
    cancelled: dict[str, int] = {}
    discarded: dict[str, int] = {}
    stp_cancelled: dict[str, int] = {}
    last_trade_seq = 0

    for action in actions:
        if isinstance(action, LimitAction):
            res = book.submit(
                order_id=action.order_id,
                owner_id=action.owner_id,
                side=action.side,
                order_type=OrderType.LIMIT,
                quantity=action.quantity,
                price=action.price,
            )
            ref_res = ref.submit(
                order_id=action.order_id,
                owner_id=action.owner_id,
                side=action.side,
                order_type=OrderType.LIMIT,
                quantity=action.quantity,
                price=action.price,
            )
            assert res == ref_res
            if res.accepted:
                assert action.order_id not in submitted
                submitted[action.order_id] = action.quantity
                filled[action.order_id] = 0
                cancelled[action.order_id] = 0
                discarded[action.order_id] = res.discarded_quantity
                stp_cancelled[action.order_id] = res.stp_cancelled_quantity
                for trade in res.trades:
                    assert trade.sequence == last_trade_seq + 1
                    last_trade_seq = trade.sequence
                    filled[trade.taker_order_id] += trade.quantity
                    filled[trade.maker_order_id] += trade.quantity
                resting = book.get_order(action.order_id)
                actual_resting = (
                    resting.remaining_quantity if resting is not None else 0
                )
                assert res.resting_quantity == actual_resting
            else:
                assert res.reject_reason == RejectReason.DUPLICATE_ORDER_ID

        elif isinstance(action, MarketAction):
            res = book.submit(
                order_id=action.order_id,
                owner_id=action.owner_id,
                side=action.side,
                order_type=OrderType.MARKET,
                quantity=action.quantity,
            )
            ref_res = ref.submit(
                order_id=action.order_id,
                owner_id=action.owner_id,
                side=action.side,
                order_type=OrderType.MARKET,
                quantity=action.quantity,
            )
            assert res == ref_res
            if res.accepted:
                submitted[action.order_id] = action.quantity
                filled[action.order_id] = 0
                cancelled[action.order_id] = 0
                discarded[action.order_id] = res.discarded_quantity
                stp_cancelled[action.order_id] = res.stp_cancelled_quantity
                for trade in res.trades:
                    assert trade.sequence == last_trade_seq + 1
                    last_trade_seq = trade.sequence
                    filled[trade.taker_order_id] += trade.quantity
                    filled[trade.maker_order_id] += trade.quantity

        elif isinstance(action, ModifyAction):
            prev_order = book.get_order(action.order_id)
            mres = book.modify(
                order_id=action.order_id,
                quantity=action.quantity,
                price=action.price,
            )
            ref_mres = ref.modify(
                order_id=action.order_id,
                quantity=action.quantity,
                price=action.price,
            )
            assert mres == ref_mres
            if mres.status == ModifyStatus.MODIFIED:
                assert prev_order is not None
                new_qty = (
                    action.quantity
                    if action.quantity is not None
                    else prev_order.remaining_quantity
                )
                delta = new_qty - prev_order.remaining_quantity
                submitted[action.order_id] += delta
                stp_cancelled[action.order_id] += mres.stp_cancelled_quantity
                for trade in mres.trades:
                    assert trade.sequence == last_trade_seq + 1
                    last_trade_seq = trade.sequence
                    filled[trade.taker_order_id] += trade.quantity
                    filled[trade.maker_order_id] += trade.quantity
                resting = book.get_order(action.order_id)
                actual_resting = (
                    resting.remaining_quantity if resting is not None else 0
                )
                assert mres.resting_quantity == actual_resting

        else:
            cres = book.cancel(action.order_id)
            ref_cres = ref.cancel(action.order_id)
            assert cres == ref_cres
            if cres.status == CancelStatus.CANCELLED:
                cancelled[action.order_id] += cres.cancelled_quantity

        # Differential check on L1/L2 market data and every known order
        assert book.market_data() == ref.market_data()
        for oid in ID_POOL:
            assert book.get_order(oid) == ref.get_order(oid)

        # Invariant 1: Book is never crossed
        md = book.market_data()
        if md.best_bid is not None and md.best_ask is not None:
            assert md.best_bid < md.best_ask

        # Invariant 2: Quantity conservation across all accepted/modified orders
        for oid, qty in submitted.items():
            resting = book.get_order(oid)
            resting_qty = resting.remaining_quantity if resting is not None else 0
            assert qty == (
                filled[oid]
                + resting_qty
                + cancelled[oid]
                + discarded[oid]
                + stp_cancelled[oid]
            )

    # Event log sequence numbers are strictly monotonic starting at 1
    events = book.events()
    assert [e.sequence for e in events] == list(range(1, len(events) + 1))

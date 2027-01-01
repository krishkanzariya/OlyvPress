import random

from olyvpress.agents.informed import InformedTrader
from olyvpress.agents.noise import NoiseTrader
from olyvpress.book import MarketDataSnapshot, OrderType, PriceLevel, Side
from olyvpress.sim.rng import derive_seed
from olyvpress.sim.types import AgentView, SubmitOrderAction


def test_noise_trader_produces_namespaced_integer_orders() -> None:
    trader = NoiseTrader(
        agent_id="noise_1",
        rng=random.Random(derive_seed(1, "agent:noise_1")),
        reference_price=100,
    )
    md = MarketDataSnapshot(
        best_bid=99,
        best_ask=101,
        spread=2,
        bids=(PriceLevel(99, 5, 1),),
        asks=(PriceLevel(101, 5, 1),),
    )
    for t in range(1, 20):
        actions = trader.on_wake(AgentView(time=t, market_data=md, own_orders=()))
        for act in actions:
            if isinstance(act, SubmitOrderAction):
                assert act.order_id.startswith("noise_1:")
                assert isinstance(act.quantity, int) and act.quantity > 0
                if act.order_type == OrderType.LIMIT:
                    assert isinstance(act.price, int) and act.price > 0


def test_informed_trader_trades_on_mispricing_signal() -> None:
    trader = InformedTrader(
        agent_id="inf_1",
        edge_ticks=2,
        quantity=4,
    )
    md = MarketDataSnapshot(
        best_bid=98,
        best_ask=102,
        spread=4,
        bids=(PriceLevel(98, 5, 1),),
        asks=(PriceLevel(102, 5, 1),),
    )

    # Signal within fair band -> no action
    assert (
        trader.on_wake(
            AgentView(time=1, market_data=md, own_orders=(), fundamental_signal=100)
        )
        == ()
    )

    # Signal >= best_ask + edge -> BUY at best_ask
    buy_actions = trader.on_wake(
        AgentView(time=2, market_data=md, own_orders=(), fundamental_signal=104)
    )
    assert buy_actions == (
        SubmitOrderAction(
            order_id="inf_1:1",
            side=Side.BUY,
            order_type=OrderType.LIMIT,
            quantity=4,
            price=102,
        ),
    )

    # Signal <= best_bid - edge -> SELL at best_bid
    sell_actions = trader.on_wake(
        AgentView(time=3, market_data=md, own_orders=(), fundamental_signal=96)
    )
    assert sell_actions == (
        SubmitOrderAction(
            order_id="inf_1:2",
            side=Side.SELL,
            order_type=OrderType.LIMIT,
            quantity=4,
            price=98,
        ),
    )

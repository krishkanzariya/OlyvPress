import random
from dataclasses import dataclass

import pytest

from olyvpress.agents.informed import InformedTrader
from olyvpress.agents.noise import NoiseTrader
from olyvpress.book import CancelStatus, ModifyStatus, OrderType, Side
from olyvpress.sim.kernel import AgentSpec, SimulationKernel
from olyvpress.sim.rng import derive_seed
from olyvpress.sim.types import (
    AgentAction,
    AgentView,
    CancelOrderAction,
    FundamentalConfig,
    LatencyConfig,
    ModifyOrderAction,
    OrderActionPayload,
    Regime,
    RegimeParams,
    RegimeWindow,
    SimEventKind,
    SimulationConfig,
    SubmitOrderAction,
)


def _sim_config(
    duration: int = 50,
    order_latency: int = 0,
    market_data_latency: int = 0,
    seed: int = 42,
) -> SimulationConfig:
    return SimulationConfig(
        duration=duration,
        latency=LatencyConfig(
            order_latency=order_latency,
            market_data_latency=market_data_latency,
        ),
        fundamental=FundamentalConfig(
            initial_value=100,
            step_interval=10,
            regimes={
                Regime.CALM: RegimeParams(step_std_ticks=1.0),
                Regime.VOLATILE: RegimeParams(step_std_ticks=3.0),
                Regime.SHOCK: RegimeParams(
                    step_std_ticks=1.0, shock_prob=1.0, shock_ticks=10
                ),
            },
            windows=(
                RegimeWindow(0, 25, Regime.CALM),
                RegimeWindow(25, 50, Regime.VOLATILE),
            ),
        ),
        seed=seed,
    )


@dataclass
class _ScriptedAgent:
    agent_id: str
    script: dict[int, tuple[AgentAction, ...]]
    views: list[AgentView]

    def on_wake(self, view: AgentView) -> tuple[AgentAction, ...]:
        self.views.append(view)
        return self.script.get(view.time, ())


def test_same_time_fundamental_before_agent_and_latency_isolation() -> None:
    # At t=10: FUNDAMENTAL_STEP executes before AGENT_WAKE.
    # order_latency=5, market_data_latency=4
    # Agent a1 submits at t=0 -> arrives at t=5 (snapshot at t=5, v=2).
    # At t=6, target_md_time = 6 - 4 = 2 < 5 -> empty book & no own_orders
    # At t=10, target_md_time = 10 - 4 = 6 >= 5 -> sees resting order & own_orders
    a1 = _ScriptedAgent(
        agent_id="a1",
        script={
            0: (
                SubmitOrderAction(
                    order_id="a1:1",
                    side=Side.BUY,
                    order_type=OrderType.LIMIT,
                    quantity=5,
                    price=99,
                ),
            ),
            6: (),
            10: (
                ModifyOrderAction(order_id="a1:1", quantity=3),
                CancelOrderAction(order_id="a1:1"),
            ),
        },
        views=[],
    )
    kernel = SimulationKernel(
        config=_sim_config(duration=20, order_latency=5, market_data_latency=4),
        agent_specs=(
            AgentSpec(agent=a1, wake_interval=2, initial_delay=0, signal_noise_std=0.0),
        ),
    )
    res = kernel.run()

    # Check fundamental step at t=10 precedes agent wake at t=10
    events_at_10 = [e for e in res.events if e.time == 10]
    assert events_at_10[0].kind == SimEventKind.FUNDAMENTAL_STEP
    assert events_at_10[1].kind == SimEventKind.AGENT_WAKE

    # Snapshot at t=0, t=4 -> empty (order didn't arrive until t=5)
    view_at_6 = next(v for v in a1.views if v.time == 6)
    assert view_at_6.market_data.best_bid is None
    assert view_at_6.own_orders == ()

    # Snapshot at t=10 -> target time 6 >= 5 -> sees resting bid and own_orders
    view_at_10 = next(v for v in a1.views if v.time == 10)
    assert view_at_10.market_data.best_bid == 99
    assert len(view_at_10.own_orders) == 1
    assert view_at_10.own_orders[0].order_id == "a1:1"

    # Modify and Cancel decided at t=10 arrive at t=15 in sequence order:
    # Modify executes first (MODIFIED), Cancel executes second (CANCELLED)
    arrivals_15 = [e for e in res.events if e.time == 15]
    assert [e.kind for e in arrivals_15] == [
        SimEventKind.EXCHANGE_MODIFY,
        SimEventKind.EXCHANGE_CANCEL,
    ]
    assert arrivals_15[0].payload == OrderActionPayload(
        order_id="a1:1", status=ModifyStatus.MODIFIED.value
    )
    assert arrivals_15[1].payload == OrderActionPayload(
        order_id="a1:1", status=CancelStatus.CANCELLED.value
    )


def test_zero_latency_and_conflicting_cancel_before_modify() -> None:
    a1 = _ScriptedAgent(
        agent_id="a1",
        script={
            0: (
                SubmitOrderAction("a1:1", Side.BUY, OrderType.LIMIT, 5, 100),
                CancelOrderAction("a1:1"),
                ModifyOrderAction("a1:1", quantity=2),
            ),
        },
        views=[],
    )
    kernel = SimulationKernel(
        config=_sim_config(duration=5, order_latency=0, market_data_latency=0),
        agent_specs=(AgentSpec(agent=a1, wake_interval=10, initial_delay=0),),
    )
    res = kernel.run()
    exch_events = [
        e
        for e in res.events
        if e.kind
        in (
            SimEventKind.EXCHANGE_SUBMIT,
            SimEventKind.EXCHANGE_CANCEL,
            SimEventKind.EXCHANGE_MODIFY,
        )
    ]
    assert [e.kind for e in exch_events] == [
        SimEventKind.EXCHANGE_SUBMIT,
        SimEventKind.EXCHANGE_CANCEL,
        SimEventKind.EXCHANGE_MODIFY,
    ]
    assert exch_events[1].payload == OrderActionPayload("a1:1", CancelStatus.CANCELLED)
    assert exch_events[2].payload == OrderActionPayload("a1:1", ModifyStatus.INACTIVE)


def test_deterministic_replay_and_rng_stream_isolation() -> None:
    def _build_kernel(seed: int, extra_noise: bool = False) -> SimulationKernel:
        cfg = _sim_config(
            duration=60, order_latency=1, market_data_latency=2, seed=seed
        )
        n1 = NoiseTrader(
            agent_id="noise_1",
            rng=random.Random(derive_seed(seed, "agent:noise_1")),
            reference_price=100,
        )
        inf1 = InformedTrader(agent_id="inf_1", edge_ticks=1, quantity=3)
        specs = [
            AgentSpec(agent=n1, wake_interval=3, initial_delay=0, wake_jitter=1),
            AgentSpec(
                agent=inf1,
                wake_interval=5,
                initial_delay=2,
                signal_noise_std=1.0,
            ),
        ]
        if extra_noise:
            n2 = NoiseTrader(
                agent_id="noise_2",
                rng=random.Random(derive_seed(seed, "agent:noise_2")),
                reference_price=100,
            )
            specs.append(AgentSpec(agent=n2, wake_interval=4, initial_delay=1))
        return SimulationKernel(config=cfg, agent_specs=specs)

    r1 = _build_kernel(seed=123).run()
    r2 = _build_kernel(seed=123).run()
    assert r1 == r2
    assert len(r1.events) > 0

    # Different seed -> different log
    r_diff = _build_kernel(seed=999).run()
    assert r_diff.events != r1.events

    # Adding another agent does not alter fundamental step events
    r_extra = _build_kernel(seed=123, extra_noise=True).run()
    f1 = [
        (e.time, e.payload)
        for e in r1.events
        if e.kind == SimEventKind.FUNDAMENTAL_STEP
    ]
    f_extra = [
        (e.time, e.payload)
        for e in r_extra.events
        if e.kind == SimEventKind.FUNDAMENTAL_STEP
    ]
    assert f1 == f_extra


def test_empty_agents_and_invalid_agent_specs() -> None:
    kernel = SimulationKernel(config=_sim_config(duration=0), agent_specs=())
    res = kernel.run()
    assert res.events == ()
    assert res.book_events == ()

    a1 = _ScriptedAgent("dup", {}, [])
    a2 = _ScriptedAgent("dup", {}, [])
    with pytest.raises(ValueError):
        SimulationKernel(
            config=_sim_config(),
            agent_specs=(
                AgentSpec(a1, wake_interval=1),
                AgentSpec(a2, wake_interval=1),
            ),
        )
    with pytest.raises(ValueError):
        AgentSpec(a1, wake_interval=0)
    with pytest.raises(ValueError):
        AgentSpec(a1, wake_interval=1, wake_jitter=-1)

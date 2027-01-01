"""Discrete-event simulation kernel with virtual clock and latency."""

from __future__ import annotations

import heapq
import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from olyvpress.book import ExchangeEvent, MarketDataSnapshot, Order, OrderBook
from olyvpress.sim.fundamental import FundamentalProcess
from olyvpress.sim.rng import derive_seed
from olyvpress.sim.types import (
    AgentAction,
    AgentView,
    AgentWakePayload,
    FundamentalStepPayload,
    ModifyOrderAction,
    OrderActionPayload,
    SimEventKind,
    SimLogEntry,
    SimPayload,
    SimulationConfig,
    SubmitOrderAction,
)

if TYPE_CHECKING:
    from olyvpress.agents.base import Agent

_PRIORITY_FUNDAMENTAL = 0
_PRIORITY_EXCHANGE = 1
_PRIORITY_AGENT_WAKE = 2


@dataclass(frozen=True, slots=True)
class AgentSpec:
    """Scheduling and signal configuration for a simulation agent."""

    agent: Agent
    wake_interval: int
    initial_delay: int = 0
    wake_jitter: int = 0
    signal_noise_std: float | None = None

    def __post_init__(self) -> None:
        if (
            isinstance(self.wake_interval, bool)
            or not isinstance(self.wake_interval, int)
            or self.wake_interval <= 0
        ):
            raise ValueError("wake_interval must be a positive integer")
        if (
            isinstance(self.initial_delay, bool)
            or not isinstance(self.initial_delay, int)
            or self.initial_delay < 0
        ):
            raise ValueError("initial_delay must be a non-negative integer")
        if (
            isinstance(self.wake_jitter, bool)
            or not isinstance(self.wake_jitter, int)
            or self.wake_jitter < 0
        ):
            raise ValueError("wake_jitter must be a non-negative integer")
        if self.signal_noise_std is not None and self.signal_noise_std < 0.0:
            raise ValueError("signal_noise_std must be >= 0.0")


@dataclass(frozen=True, slots=True)
class SimulationResult:
    """Immutable output of a completed simulation run."""

    events: tuple[SimLogEntry, ...]
    book_events: tuple[ExchangeEvent, ...]
    final_market_data: MarketDataSnapshot


@dataclass(frozen=True, slots=True)
class _SnapshotRecord:
    timestamp: int
    version: int
    market_data: MarketDataSnapshot
    own_orders_by_owner: dict[str, tuple[Order, ...]]


@dataclass(slots=True)
class _ScheduledEvent:
    time: int
    priority: int
    sequence: int
    kind: SimEventKind
    actor_id: str | None
    action: AgentAction | None = None


class SimulationKernel:
    """Single-process deterministic discrete-event simulation kernel."""

    def __init__(
        self,
        config: SimulationConfig,
        agent_specs: Sequence[AgentSpec],
    ) -> None:
        self._config = config
        self._specs_by_id: dict[str, AgentSpec] = {}
        for spec in agent_specs:
            aid = spec.agent.agent_id
            if aid in self._specs_by_id:
                raise ValueError(f"Duplicate agent_id: {aid}")
            self._specs_by_id[aid] = spec

        self._now: int = 0
        self._next_seq: int = 1
        self._heap: list[tuple[int, int, int, _ScheduledEvent]] = []
        self._book = OrderBook()
        self._known_order_ids: list[str] = []
        self._fundamental = FundamentalProcess(
            config=config.fundamental,
            rng=random.Random(derive_seed(config.seed, "fundamental")),
        )
        self._wake_rngs: dict[str, random.Random] = {
            aid: random.Random(derive_seed(config.seed, f"wake:{aid}"))
            for aid in self._specs_by_id
        }
        self._signal_rngs: dict[str, random.Random] = {
            aid: random.Random(derive_seed(config.seed, f"informed_signal:{aid}"))
            for aid, spec in self._specs_by_id.items()
            if spec.signal_noise_std is not None
        }
        self._snapshots: list[_SnapshotRecord] = [
            _SnapshotRecord(
                timestamp=0,
                version=1,
                market_data=self._book.market_data(),
                own_orders_by_owner={},
            )
        ]
        self._log: list[SimLogEntry] = []

    @property
    def now(self) -> int:
        """Return the current virtual clock timestamp."""
        return self._now

    def run(self) -> SimulationResult:
        """Execute the simulation up to `config.duration` and return results."""
        step_interval = self._config.fundamental.step_interval
        if step_interval <= self._config.duration:
            self._schedule(
                time=step_interval,
                priority=_PRIORITY_FUNDAMENTAL,
                kind=SimEventKind.FUNDAMENTAL_STEP,
                actor_id=None,
            )

        for aid, spec in self._specs_by_id.items():
            if spec.initial_delay <= self._config.duration:
                self._schedule(
                    time=spec.initial_delay,
                    priority=_PRIORITY_AGENT_WAKE,
                    kind=SimEventKind.AGENT_WAKE,
                    actor_id=aid,
                )

        while self._heap:
            time, _prio, seq, event = heapq.heappop(self._heap)
            if time > self._config.duration:
                break
            self._now = time
            self._dispatch(seq, event)

        return SimulationResult(
            events=tuple(self._log),
            book_events=self._book.events(),
            final_market_data=self._book.market_data(),
        )

    def _schedule(
        self,
        time: int,
        priority: int,
        kind: SimEventKind,
        actor_id: str | None,
        action: AgentAction | None = None,
    ) -> None:
        if time < self._now:
            raise ValueError(f"Cannot schedule event in the past: {time} < {self._now}")
        seq = self._next_seq
        self._next_seq += 1
        ev = _ScheduledEvent(
            time=time,
            priority=priority,
            sequence=seq,
            kind=kind,
            actor_id=actor_id,
            action=action,
        )
        heapq.heappush(self._heap, (time, priority, seq, ev))

    def _dispatch(self, seq: int, event: _ScheduledEvent) -> None:
        if event.kind == SimEventKind.FUNDAMENTAL_STEP:
            new_val = self._fundamental.step(self._now)
            regime = self._fundamental.current_regime(self._now)
            self._record_log(
                seq=seq,
                kind=SimEventKind.FUNDAMENTAL_STEP,
                actor_id=None,
                payload=FundamentalStepPayload(regime=regime, value=new_val),
            )
            next_step = self._now + self._config.fundamental.step_interval
            if next_step <= self._config.duration:
                self._schedule(
                    time=next_step,
                    priority=_PRIORITY_FUNDAMENTAL,
                    kind=SimEventKind.FUNDAMENTAL_STEP,
                    actor_id=None,
                )
            return

        if event.kind == SimEventKind.AGENT_WAKE:
            assert event.actor_id is not None
            self._handle_agent_wake(seq, event.actor_id)
            return

        assert event.actor_id is not None
        assert event.action is not None
        self._handle_exchange_action(seq, event.actor_id, event.action)

    def _handle_agent_wake(self, seq: int, agent_id: str) -> None:
        spec = self._specs_by_id[agent_id]
        target_time = self._now - self._config.latency.market_data_latency
        snap = self._latest_snapshot(target_time)
        own_orders = snap.own_orders_by_owner.get(agent_id, ())

        signal: int | None = None
        if spec.signal_noise_std is not None:
            sig_rng = self._signal_rngs[agent_id]
            raw_sig = self._fundamental.value + sig_rng.gauss(
                0.0, spec.signal_noise_std
            )
            signal = max(1, round(raw_sig))

        view = AgentView(
            time=self._now,
            market_data=snap.market_data,
            own_orders=own_orders,
            fundamental_signal=signal,
        )
        actions = spec.agent.on_wake(view)
        self._record_log(
            seq=seq,
            kind=SimEventKind.AGENT_WAKE,
            actor_id=agent_id,
            payload=AgentWakePayload(
                action_count=len(actions),
                snapshot_time=snap.timestamp,
                snapshot_version=snap.version,
            ),
        )

        arrival_time = self._now + self._config.latency.order_latency
        if arrival_time <= self._config.duration:
            for action in actions:
                kind = self._action_kind(action)
                self._schedule(
                    time=arrival_time,
                    priority=_PRIORITY_EXCHANGE,
                    kind=kind,
                    actor_id=agent_id,
                    action=action,
                )

        wake_rng = self._wake_rngs[agent_id]
        jitter = wake_rng.randint(0, spec.wake_jitter) if spec.wake_jitter > 0 else 0
        next_wake = self._now + spec.wake_interval + jitter
        if next_wake <= self._config.duration:
            self._schedule(
                time=next_wake,
                priority=_PRIORITY_AGENT_WAKE,
                kind=SimEventKind.AGENT_WAKE,
                actor_id=agent_id,
            )

    def _handle_exchange_action(
        self, seq: int, agent_id: str, action: AgentAction
    ) -> None:
        if isinstance(action, SubmitOrderAction):
            sres = self._book.submit(
                order_id=action.order_id,
                owner_id=agent_id,
                side=action.side,
                order_type=action.order_type,
                quantity=action.quantity,
                price=action.price,
            )
            if sres.accepted and sres.resting_quantity > 0:
                self._known_order_ids.append(action.order_id)
            status = (
                "ACCEPTED"
                if sres.accepted
                else (
                    sres.reject_reason.value
                    if sres.reject_reason is not None
                    else "REJECTED"
                )
            )
            self._record_log(
                seq=seq,
                kind=SimEventKind.EXCHANGE_SUBMIT,
                actor_id=agent_id,
                payload=OrderActionPayload(order_id=action.order_id, status=status),
            )
        elif isinstance(action, ModifyOrderAction):
            mres = self._book.modify(
                order_id=action.order_id,
                quantity=action.quantity,
                price=action.price,
            )
            self._record_log(
                seq=seq,
                kind=SimEventKind.EXCHANGE_MODIFY,
                actor_id=agent_id,
                payload=OrderActionPayload(
                    order_id=action.order_id, status=mres.status.value
                ),
            )
        else:
            cres = self._book.cancel(action.order_id)
            self._record_log(
                seq=seq,
                kind=SimEventKind.EXCHANGE_CANCEL,
                actor_id=agent_id,
                payload=OrderActionPayload(
                    order_id=action.order_id, status=cres.status.value
                ),
            )

        self._record_snapshot()

    def _record_snapshot(self) -> None:
        active_by_owner: dict[str, list[Order]] = {}
        still_active: list[str] = []
        for oid in self._known_order_ids:
            order = self._book.get_order(oid)
            if order is not None:
                still_active.append(oid)
                active_by_owner.setdefault(order.owner_id, []).append(order)
        self._known_order_ids = still_active
        frozen_owners = {
            owner: tuple(orders) for owner, orders in active_by_owner.items()
        }
        self._snapshots.append(
            _SnapshotRecord(
                timestamp=self._now,
                version=len(self._snapshots) + 1,
                market_data=self._book.market_data(),
                own_orders_by_owner=frozen_owners,
            )
        )

    def _latest_snapshot(self, target_time: int) -> _SnapshotRecord:
        if target_time < 0:
            return self._snapshots[0]
        lo = 0
        hi = len(self._snapshots) - 1
        best_idx = 0
        while lo <= hi:
            mid = (lo + hi) // 2
            if self._snapshots[mid].timestamp <= target_time:
                best_idx = mid
                lo = mid + 1
            else:
                hi = mid - 1
        return self._snapshots[best_idx]

    def _record_log(
        self,
        seq: int,
        kind: SimEventKind,
        actor_id: str | None,
        payload: SimPayload,
    ) -> None:
        self._log.append(
            SimLogEntry(
                time=self._now,
                sequence=seq,
                kind=kind,
                actor_id=actor_id,
                payload=payload,
            )
        )

    @staticmethod
    def _action_kind(action: AgentAction) -> SimEventKind:
        if isinstance(action, SubmitOrderAction):
            return SimEventKind.EXCHANGE_SUBMIT
        if isinstance(action, ModifyOrderAction):
            return SimEventKind.EXCHANGE_MODIFY
        return SimEventKind.EXCHANGE_CANCEL

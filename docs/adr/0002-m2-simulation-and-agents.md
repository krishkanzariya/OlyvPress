# ADR 0002: M2 Discrete-Event Simulation Kernel & Agents

- **Status:** Accepted
- **Date:** 2027-01-01
- **Context:** Milestone 2 adds a single-process, deterministic discrete-event simulation kernel, configurable latency, a hidden fundamental value process with regimes, and noise and informed trading agents.

## 1. Public Interface Contracts

### `src/olyvpress/sim/types.py`
- `Regime(StrEnum)`: `CALM`, `VOLATILE`, `SHOCK`
- `SimEventKind(StrEnum)`: `FUNDAMENTAL_STEP`, `AGENT_WAKE`, `EXCHANGE_SUBMIT`, `EXCHANGE_MODIFY`, `EXCHANGE_CANCEL`
- `LatencyConfig(order_latency: int, market_data_latency: int)` (`>= 0`)
- `RegimeParams(step_std_ticks: float, shock_prob: float = 0.0, shock_ticks: int = 0, shock_up_prob: float = 0.5)`
- `RegimeWindow(start_time: int, end_time: int, regime: Regime)` (`0 <= start_time < end_time`, non-overlapping)
- `FundamentalConfig(initial_value: int, step_interval: int, regimes: dict[Regime, RegimeParams], windows: tuple[RegimeWindow, ...], default_regime: Regime = Regime.CALM)`
- `SubmitOrderAction`, `ModifyOrderAction`, `CancelOrderAction` (`AgentAction` union)
- `AgentView(time: int, market_data: MarketDataSnapshot, own_orders: tuple[Order, ...], fundamental_signal: int | None)`
- Structured frozen log payloads: `FundamentalStepPayload`, `AgentWakePayload`, `OrderActionPayload`, `ExchangeResultPayload`
- `SimLogEntry(time: int, sequence: int, kind: SimEventKind, actor_id: str | None, payload: SimPayload)`
- `SimulationConfig(duration: int, latency: LatencyConfig, fundamental: FundamentalConfig, seed: int)`
- `SimulationResult(events: tuple[SimLogEntry, ...], book_events: tuple[ExchangeEvent, ...], final_market_data: MarketDataSnapshot)`
- All config dataclasses validate invariants in `__post_init__` and raise `ValueError` on invalid values.

### `src/olyvpress/sim/rng.py`
- `derive_seed(master_seed: int, component: str) -> int`: deterministic SHA-256 derivation (`int.from_bytes(sha256(f"{master_seed}:{component}".encode("utf-8")).digest(), "big")`). Never uses Python's `hash()`.

### `src/olyvpress/sim/fundamental.py`
- `FundamentalProcess(config: FundamentalConfig, rng: random.Random)`:
  - `value` (`int >= 1`), `current_regime(time: int) -> Regime`, `step(time: int) -> int` (uses `round(rng.gauss(...))`, clamped to `max(1, ...)`).

### `src/olyvpress/sim/kernel.py`
- `AgentSpec(agent: Agent, wake_interval: int, initial_delay: int = 0, wake_jitter: int = 0, signal_noise_std: float | None = None)`
- `SimulationKernel(config: SimulationConfig, agent_specs: Sequence[AgentSpec])` -> `now`, `run() -> SimulationResult`

### `src/olyvpress/agents/`
- `Agent(Protocol)`: `agent_id: str`, `on_wake(view: AgentView) -> tuple[AgentAction, ...]`
- `NoiseTrader`, `InformedTrader`: generate globally unique agent-namespaced order IDs `f"{agent_id}:{seq}"`.

## 2. Final Event Lifecycle & Semantics

1. **Event Ordering & Same-Timestamp Priority:**
   - Min-heap ordered by `(time: int, priority: int, sequence: int)`:
     - `priority`: `FUNDAMENTAL_STEP` (`0`) < `EXCHANGE_*` (`1`) < `AGENT_WAKE` (`2`).
     - `sequence`: 1-based monotonic integer assigned at `schedule()` time.
   - At timestamp `t`, `V(t)` is updated *before* any `AGENT_WAKE` at `t` executes, so `V(t)` is consistently defined as the post-step value at `t`.
   - Scheduling `time < self.now` raises `ValueError`. No wall-clock time is used.

2. **Market-Data & Private Order-Status Latency (`L_md >= 0`):**
   - Kernel records immutable `SnapshotRecord(timestamp, version, market_data, own_orders_by_owner)` entries with a 1-based monotonic `version`.
   - At wake time `t`, an agent receives both `market_data` and `own_orders` from the record with the largest `(timestamp, version)` satisfying `timestamp <= t - L_md` (or initial `t = 0` empty snapshot if `t - L_md < 0`).
   - When `L_md == 0`, an agent at `t` sees the latest snapshot with `timestamp <= t` (highest `version`).
   - Agents never receive `OrderBook` or `FundamentalProcess` references.

3. **Order Latency (`L_ord >= 0`):**
   - Actions decided at `t` arrive at `t + L_ord` (`t` when `L_ord == 0`, executed after the deciding `AGENT_WAKE` via `sequence`).
   - Simultaneous conflicting actions at `t + L_ord` execute deterministically in `(time, priority, sequence)` order.

4. **Regime Windows, Signals & Rounding:**
   - `RegimeWindow(start_time, end_time, regime)` covers `[start_time, end_time)`; if `t` falls outside all explicit windows, `default_regime` applies.
   - `InformedTrader` receives `fundamental_signal = max(1, round(V(t) + signal_rng.gauss(0, signal_noise_std)))` (Python round-half-to-even) and compares it against delayed `best_ask + edge_ticks` / `best_bid - edge_ticks`.

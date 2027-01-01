# Learning Progress

This file tracks concepts introduced in OlyvPress so you can study and defend them in depth (especially for interviews).

---

## Milestone 1: Limit Order Book & Matching Engine

### Concepts Introduced
- **Price-Time Priority (FIFO):** Orders are ranked first by best price (highest bid, lowest ask) and second by arrival time at that price.
- **Maker vs. Taker Execution:** Resting liquidity is the *maker*; an incoming aggressive order is the *taker*. Trades execute at the **maker's** resting price (price improvement goes to the taker).
- **Order Types & Time-in-Force Semantics:** Limit orders rest any unfilled remainder; market orders never rest and discard any unfilled remainder.
- **Order Modification Priority Rules:** Reducing size at the same price preserves queue priority; increasing size or changing price loses queue priority and triggers immediate re-matching.
- **Self-Trade Prevention (STP):** Prevents wash trading / artificial volume by stopping an incoming order from matching against the same owner's resting order.
- **L1 vs. L2 Market Data:** L1 = best bid, best ask, spread; L2 = aggregated quantity and order count per price level.

### Engineering Principles Demonstrated
- **Integer-Tick Representation:** Avoiding IEEE-754 floating-point drift in financial quantities and prices (`bool` exclusion in Python `isinstance` checks).
- **Immutable Public Snapshots vs. Mutable Internal State:** Returning frozen dataclasses (`Order`, `Trade`, `MarketDataSnapshot`, `ExchangeEvent`) prevents callers from corrupting internal book invariants.
- **State-Invariant Rejection:** Invalid or duplicate orders never mutate book state or consume IDs.
- **Differential Testing (Oracle Pattern):** Comparing a fast/structured `OrderBook` against a simple, obviously-correct `ReferenceMatcher` using Hypothesis property-based generation.
- **Conservation Invariants:** Accounting for every unit of submitted quantity (`filled + resting + cancelled + discarded + stp_cancelled`).

### Interview Questions You Should Be Able to Answer
1. Why do trades execute at the resting order's price instead of the incoming order's price?
2. Why does reducing an order's quantity keep its FIFO priority, while increasing quantity loses it?
3. What happens in Python if you check `isinstance(True, int)`? How did we guard against that?
4. Why is `best_bid < best_ask` an invariant after every matching step, and when could a book ever appear crossed in real exchanges?
5. Why use a slow list-based reference matcher in tests alongside unit tests? What bug did unit tests catch that our first property test missed?
6. What is the time complexity of `submit`, `modify`, and `cancel` in our current `OrderBook`, and how would you optimize `O(P)` and `O(Q)` if needed?

---

## Milestone 2: Discrete-Event Simulation, Latency & Agents

### Concepts Introduced
- **Discrete-Event Simulation (DES) & Virtual Clock:** Time advances only from event to event via a min-heap; no wall-clock time is ever read.
- **Event Priority & Tie-Breaking:** Same-timestamp ordering `(time, priority, sequence)` ensures deterministic causality (`FUNDAMENTAL_STEP` before `AGENT_WAKE`, and FIFO order among simultaneous exchange arrivals).
- **Information Channel Latency:** Agents see delayed public `MarketDataSnapshot`s AND delayed private `own_orders` (`<= t - market_data_latency`), preventing look-ahead bias.
- **Fundamental Value & Regimes:** Hidden `V(t)` evolving under `CALM`, `VOLATILE`, and `SHOCK` windows, observed only as a noisy signal by informed traders.
- **Independent RNG Streams:** Using SHA-256 (`derive_seed`) rather than Python's randomized `hash()` ensures identical replay across processes and prevents one agent from perturbing another agent's or the fundamental process's random draws.

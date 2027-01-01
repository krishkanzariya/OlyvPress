# OlyvPress Technical Decisions

This log summarizes key technical and architectural decisions. Detailed interface decisions are recorded in `docs/adr/`.

---

## TD-001: Integer Prices and Quantities (`int` ticks, no `float` or `bool`)
- **Date:** 2027-01-01
- **Context:** Financial matching engines must avoid floating-point rounding errors in price comparisons and quantity conservation.
- **Decision:** All prices (in ticks) and quantities in `olyvpress.book` must be positive `int` values. Because `bool` subclasses `int` in Python, validation explicitly rejects `bool` (`isinstance(v, int) and not isinstance(v, bool) and v > 0`).
- **Alternatives Considered:** `Decimal` (slower, unnecessary when prices are integer ticks), `float` (rejected due to precision drift).
- **Consequences:** Exact arithmetic and conservation invariants; strategy/analytics maths in later milestones (M4+) will convert ticks to floats only outside the exchange core.

## TD-002: M1 Public Interface (`owner_id`, `modify`, STP, Event Log, L2 Snapshot)
- **Date:** 2027-01-01
- **ADR:** [docs/adr/0001-m1-exchange-interface.md](file:///home/krishkanzariya/Desktop/OlyvPress/docs/adr/0001-m1-exchange-interface.md)
- **Decision:**
  - `modify()` interprets `quantity` as the **new total remaining quantity**; reduce-only at unchanged price preserves FIFO priority, while price changes or quantity increases lose priority and re-match immediately.
  - Self-trade prevention cancels the **incoming remainder** (preserving prior fills against other owners and leaving the resting order untouched) rather than cancelling the resting maker.
  - `Trade.sequence` and `ExchangeEvent.sequence` are separate 1-based monotonic counters per `OrderBook` instance.
  - Public APIs return only frozen dataclasses (`slots=True`) and `StrEnum`s; mutable `_RestingOrder` state remains private.
- **Trade-offs:** Returning full `events()` tuple is simple and immutable for M1, though long simulations will later need streaming/bounded retention.

## TD-003: Per-Level `dict[int, deque[_RestingOrder]]` Data Structure
- **Date:** 2027-01-01
- **Context:** M1 prioritizes correctness and clarity over premature optimization (`docs/CONTEXT.md`).
- **Decision:** Use a `dict` mapping integer price to a `collections.deque` of `_RestingOrder`s, plus `_active_orders: dict[str, _RestingOrder]` and `_seen_ids: set[str]`.
- **Alternatives Considered:** `heapq` / sorted tree (`sortedcontainers`) for O(1) best-price lookup; rejected for M1 to avoid extra dependencies or complex lazy-deletion bugs before M1 differential tests were in place.
- **Consequences:** `O(1)` FIFO append/pop at best level; `O(P)` `min`/`max` over active price levels and `O(Q)` `deque.remove()` on cancel/priority-losing modify. Easy to swap later without changing the public interface.

## TD-004: Independent List-Based Reference Matcher for Differential Testing
- **Date:** 2027-01-01
- **Decision:** Implemented `tests/book/reference_matcher.py` as a simple `O(N log N)` list-sorting oracle sharing zero matching/queue code with `OrderBook`.
- **Consequences:** High confidence in FIFO, price-level sweeps, `modify` priority rules, STP, and L2 aggregation under Hypothesis sequences.

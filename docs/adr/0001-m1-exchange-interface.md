# ADR 0001: M1 Exchange Specification & Public Interface

- **Status:** Proposed (Finalized for Review)
- **Date:** 2027-01-01
- **Context:** Milestone 1 extends `olyvpress.book` to a complete single-instrument exchange matching engine with order ownership, order modification, self-trade prevention (STP), a deterministic event log, and L1/L2 market data snapshots.

## 1. Public Interface Contracts

### Enums (`enum.StrEnum`)
- `Side`: `BUY`, `SELL`
- `OrderType`: `LIMIT`, `MARKET`
- `RejectReason`: `DUPLICATE_ORDER_ID`, `INVALID_ORDER_ID`, `INVALID_OWNER_ID`, `INVALID_SIDE`, `INVALID_ORDER_TYPE`, `INVALID_QUANTITY`, `INVALID_PRICE`
- `CancelStatus`: `CANCELLED`, `NOT_FOUND`, `INACTIVE`
- `ModifyStatus`: `MODIFIED`, `NOT_FOUND`, `INACTIVE`, `REJECTED`
- `EventType`: `ORDER_ACCEPTED`, `ORDER_REJECTED`, `TRADE`, `ORDER_RESTED`, `ORDER_DISCARDED`, `ORDER_CANCELLED`, `ORDER_MODIFIED`, `SELF_TRADE_PREVENTED`

### Frozen Data Types (`@dataclass(frozen=True, slots=True)`)
- `Trade(sequence: int, maker_order_id: str, taker_order_id: str, maker_owner_id: str, taker_owner_id: str, price: int, quantity: int, taker_side: Side)`
- `Order(order_id: str, owner_id: str, side: Side, price: int, quantity: int, remaining_quantity: int)`
- `PriceLevel(price: int, quantity: int, order_count: int)`
- `MarketDataSnapshot(best_bid: int | None, best_ask: int | None, spread: int | None, bids: tuple[PriceLevel, ...], asks: tuple[PriceLevel, ...])`
- `ExchangeEvent(sequence: int, event_type: EventType, order_id: str, owner_id: str | None, side: Side | None, price: int | None, quantity: int | None, trade: Trade | None, reason: str | None)`
- `SubmitResult(accepted: bool, order_id: str, trades: tuple[Trade, ...], resting_quantity: int, discarded_quantity: int, stp_cancelled_quantity: int, reject_reason: RejectReason | None, stp_reason: str | None)`
- `ModifyResult(status: ModifyStatus, order_id: str, trades: tuple[Trade, ...], resting_quantity: int, stp_cancelled_quantity: int, reject_reason: RejectReason | None, stp_reason: str | None)`
- `CancelResult(status: CancelStatus, order_id: str, cancelled_quantity: int)`

### `OrderBook` Methods
- `submit(order_id: str, owner_id: str, side: Side, order_type: OrderType, quantity: int, price: int | None = None) -> SubmitResult`
- `modify(order_id: str, quantity: int | None = None, price: int | None = None) -> ModifyResult`
- `cancel(order_id: str) -> CancelResult`
- `best_bid() -> int | None`
- `best_ask() -> int | None`
- `bids() -> tuple[PriceLevel, ...]`
- `asks() -> tuple[PriceLevel, ...]`
- `market_data() -> MarketDataSnapshot`
- `get_order(order_id: str) -> Order | None`
- `events() -> tuple[ExchangeEvent, ...]`

## 2. Detailed Behavioural Specifications

1. **Modify Semantics**:
   - `quantity` is the **new total remaining (open) quantity** of the resting order.
   - Zero, negative, `bool`, or non-`int` `quantity` (and `<= 0`, `bool`, or non-`int` `price`, or both `quantity=None` and `price=None`) is **rejected** (`ModifyStatus.REJECTED`) and mutates no book state.
   - **Priority retention**: If `price` is unchanged (`price is None` or `price == current.price`) AND `new_quantity <= current.remaining_quantity`, the order updates in place (`quantity = new_quantity`, `remaining_quantity = new_quantity`) and **retains its FIFO position**.
   - **Priority loss**: If `price` changes (`price is not None and price != current.price`) OR `new_quantity > current.remaining_quantity`, the order is removed from its queue (losing FIFO priority), updated, and **immediately matched** against the opposite book before any unfilled remainder rests at the tail of the new price level.

2. **Self-Trade Prevention (STP) Policy**:
   - During matching (`submit` or priority-losing `modify`), if the top resting maker has `maker.owner_id == taker.owner_id`, matching **stops immediately**.
   - Any **partial fills against other owners' orders earlier in the same sweep remain executed**.
   - The **incoming remainder is cancelled/discarded** (never rested), `stp_cancelled_quantity` is set to that remainder, and `stp_reason` explains the prevention.
   - The **resting maker order is untouched** (keeps its `remaining_quantity` and FIFO priority).

3. **Deterministic Event Ordering**:
   - `Trade.sequence` and `ExchangeEvent.sequence` are **independent, monotonically increasing, 1-based per-`OrderBook` counters**: `Trade.sequence` increments by `1` per executed trade, while `ExchangeEvent.sequence` increments by `1` per recorded event.
   - `ExchangeEvent` records are frozen.
   - `submit` (accepted): `ORDER_ACCEPTED` -> `TRADE`* -> (`SELF_TRADE_PREVENTED` | `ORDER_RESTED` | `ORDER_DISCARDED` if remainder > 0).
   - `submit` (rejected): `ORDER_REJECTED` (book state and `_seen_ids` unchanged).
   - `modify` (accepted): `ORDER_MODIFIED` -> `TRADE`* -> (`SELF_TRADE_PREVENTED` | `ORDER_RESTED` if remainder > 0).
   - `modify` (rejected): `ORDER_REJECTED` (book state unchanged). `NOT_FOUND` / `INACTIVE` emit no event.
   - `cancel` (cancelled): `ORDER_CANCELLED`. `NOT_FOUND` / `INACTIVE` emit no event.

4. **L2 Market Data**:
   - `bids()` (descending) and `asks()` (ascending) return `PriceLevel(price, quantity, order_count)` where `quantity` is the aggregated `remaining_quantity` and `order_count` is the number of resting orders at `price`.
   - `market_data()` returns `MarketDataSnapshot` with `best_bid`, `best_ask`, `spread` (`best_ask - best_bid` if both exist else `None`), `bids`, and `asks`.

## 3. Acceptance Criteria

- All unit and property-based differential tests pass against an independent list-based `ReferenceMatcher`.
- Book is never crossed (`best_bid < best_ask`), trades execute at resting price, FIFO priority is preserved on partial fills and reduce-only modifies, and quantity is conserved across all operations.
- CI enforces: `ruff check .`, `ruff format --check .`, `mypy src`, `pytest` with `>= 90%` branch coverage on `olyvpress.book` and `>= 75%` overall (separate checks), and `pip-audit` vulnerability scanning.

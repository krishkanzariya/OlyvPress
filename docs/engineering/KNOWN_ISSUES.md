# Known Issues and Technical Debt

## Active Issues / Limitations

### KI-001: Price-Level Lookup Complexity (`O(P)`)
- **Component:** `src/olyvpress/book/order_book.py` (`best_bid`, `best_ask`, `_match`)
- **Description:** Uses `min(opposite_book)` and `max(opposite_book)` over active price keys, which scales linearly with the number of distinct price levels (`P`).
- **Impact:** Low for narrow price ranges in M1; may affect throughput when aiming for the 10,000 events/sec target (Section 7) with wide/sparse books.
- **Planned Resolution:** Benchmark in M2/M5 and replace with a heap + lazy deletion or sorted key structure if needed.

### KI-002: Queue Removal Complexity on Cancel / Priority-Losing Modify (`O(Q)`)
- **Component:** `src/olyvpress/book/order_book.py` (`_remove_resting_order`)
- **Description:** `deque.remove(resting_order)` scans the queue at that price level linearly (`O(Q)`).
- **Impact:** Negligible for small queues; would degrade if thousands of orders rest at a single tick.
- **Planned Resolution:** Replace `deque` with an intrusive doubly-linked list or tombstone flag if profiling shows a bottleneck.

### KI-003: Unbounded In-Memory Event Log and Seen-ID Set
- **Component:** `src/olyvpress/book/order_book.py` (`_events`, `_seen_ids`)
- **Description:** `self._events` and `self._seen_ids` grow monotonically for the lifetime of an `OrderBook` instance.
- **Impact:** Acceptable for single simulation runs in M1–M4; very long multi-million-event runs would consume significant RAM.
- **Planned Resolution:** Address in M2/M5 if streaming/chunked event sinks are needed.

### KI-004: Remote CI Not Yet Verified
- **Component:** `.github/workflows/ci.yml`
- **Description:** Git repository is initialized locally, but no GitHub remote or user identity is configured yet, so GitHub Actions has not executed remotely.
- **Planned Resolution:** Configure Git identity, push to GitHub, and verify CI run.

### KI-005: `pip-audit` Skips Local Editable Package
- **Component:** `pip-audit` check
- **Description:** `pip-audit` prints a skip notice for `olyvpress (0.1.0)` because it is a local package not published on PyPI. All third-party dependencies are audited.

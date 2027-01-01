# OlyvPress Project Status

**Last Updated:** 2027-01-01

## Current Milestone and Phase
- **Current Milestone:** M1 — Complete Exchange (`src/olyvpress/book/`)
- **Phase:** M1 closure (implemented & locally verified; awaiting Git identity/remote to push and verify CI)

## Completed Tasks (Locally Verified)
- **Project Setup:** Python 3.12 `src/` layout (`pyproject.toml`), `pytest`, `hypothesis`, `ruff`, `mypy --strict`, `pytest-cov`, `pip-audit`, `.gitignore`, `README.md`, and `.github/workflows/ci.yml`.
- **Context & Rules:** Saved `docs/CONTEXT.md` from `OLYVPRESS_CONTEXT.md` and updated `AGENTS.md`.
- **M1 Exchange Core (`src/olyvpress/book/`):**
  - Integer-only prices (ticks) and quantities; `StrEnum` types; frozen snapshot dataclasses.
  - Limit and market orders with price-time (FIFO) priority; trades execute at resting maker price; unfilled market remainder discarded.
  - Order ownership (`owner_id`) on orders, `Order`, and `Trade`.
  - `modify()` with in-place priority retention (reduce-only at same price) and priority loss + immediate re-match (price change or quantity increase).
  - Self-trade prevention (STP): stops matching on `maker.owner_id == taker.owner_id`, preserves prior partial fills against other owners, leaves resting order untouched, cancels incoming remainder, and reports `stp_cancelled_quantity` and `stp_reason`.
  - Immutable `ExchangeEvent` audit log with 1-based monotonic `sequence` (independent of 1-based `Trade.sequence`).
  - L1/L2 `MarketDataSnapshot` (`best_bid`, `best_ask`, `spread`, `bids`, `asks` with `PriceLevel(price, quantity, order_count)`).
  - Permanent rejection of reused `order_id`s after acceptance (including after cancel, full fill, market discard, and STP).
- **M1 Testing & Documentation:**
  - ADR recorded in `docs/adr/0001-m1-exchange-interface.md`.
  - Unit tests (`tests/book/test_order_book.py`), independent slow `ReferenceMatcher` (`tests/book/reference_matcher.py`), and Hypothesis differential + conservation property tests (`tests/book/test_order_book_properties.py`).
- **Local Git Initialization:** Initialized `main` branch and staged files (no commits yet).

## In-Progress Tasks
- **M1 Final Closure:** Initial Git commit, GitHub remote configuration, push to `origin main`, and remote CI verification.
- **Project Memory System:** Establishing `PROJECT_STATUS.md`, `CHANGELOG.md`, and `docs/engineering/` files.

## Pending Tasks
- **M1:** Create initial commit, push to GitHub, verify `.github/workflows/ci.yml` passes remotely, and tag `v0.1.0-m1-complete`.
- **M2 (Weeks 4–5):** Discrete-event simulation kernel (virtual clock, sequence tie-breaking), configurable latency, hidden fundamental value regimes (calm/volatile/shock), noise and informed agents, deterministic replay tests.
- **M3–M7:** Accounting & risk metrics (M3), market-making strategies (M4), experiment runner & study (M5), replay dashboard & Docker (M6), final docs & v1.0 release (M7).

## Known Blockers
- **Remote CI Verification:** No GitHub remote is configured and `git config user.name` / `user.email` are not yet set, so the initial commit and remote GitHub Actions run cannot execute yet.

## Latest Test and Quality-Check Results (Local)
| Check | Scope | Result | Status |
|---|---|---|---|
| `.venv/bin/ruff check .` | Entire repo | `All checks passed!` | Locally verified |
| `.venv/bin/ruff format --check .` | 15 files | `15 files already formatted` | Locally verified |
| `.venv/bin/mypy src` | 4 source files (`strict = true`) | `Success: no issues found` | Locally verified |
| `.venv/bin/pytest --cov=olyvpress.book --cov-branch --cov-fail-under=90 tests/book` | 13 tests | `13 passed`, `97.46%` branch coverage | Locally verified |
| `.venv/bin/pytest --cov=olyvpress --cov-branch --cov-fail-under=75` | 14 tests | `14 passed`, `97.46%` branch coverage | Locally verified |
| `.venv/bin/pip-audit` | Installed environment | `No known vulnerabilities found` (skips local `olyvpress`) | Locally verified |
| GitHub Actions CI | `.github/workflows/ci.yml` | Not yet run | **Not CI-verified** |

## Next Three Recommended Actions
1. Set `git config user.name` and `git config user.email`, then create the initial commit on `main`.
2. Create an empty GitHub repository, add `origin`, push `main`, and verify all GitHub Actions jobs pass remotely; then tag `v0.1.0-m1-complete`.
3. Begin M2 planning (discrete-event simulation kernel, virtual clock, regimes, and noise/informed agents) per `docs/CONTEXT.md`.

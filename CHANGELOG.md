# Changelog

All notable changes to OlyvPress are documented in this file.
Versioning follows Semantic Versioning (`MAJOR.MINOR.PATCH`), with milestone pre-1.0 tags (e.g. `v0.1.0-m1-complete`).

## [Unreleased]

### Added
- Project memory and engineering history system (`PROJECT_STATUS.md`, `CHANGELOG.md`, `docs/engineering/DEVLOG.md`, `DECISIONS.md`, `KNOWN_ISSUES.md`, `LEARNINGS.md`).

## [0.1.0] — M1 (Locally Verified; Tag Pending Remote Push)

### Added
- Python 3.12 `src/olyvpress/` package layout, `pyproject.toml`, `README.md`, `.gitignore`, and GitHub Actions CI workflow (`.github/workflows/ci.yml`).
- `olyvpress.book`: deterministic single-instrument limit order book (`OrderBook`) with integer tick prices and quantities.
- Limit and market orders with price-time (FIFO) priority, partial fills at resting maker price, and market-remainder discard.
- Order ownership (`owner_id`) on `submit()`, `Order`, and `Trade`.
- `modify(order_id, quantity, price)` with reduce-only FIFO priority retention and priority-loss re-matching on price change or quantity increase.
- Self-trade prevention (STP) cancelling incoming remainder on same-owner match.
- Immutable `ExchangeEvent` audit log (`events()`) and L1/L2 `MarketDataSnapshot` (`market_data()`).
- Unit tests, independent `ReferenceMatcher`, and Hypothesis differential + quantity-conservation tests (`97.46%` local branch coverage).
- Branch coverage gates (`>= 90%` book, `>= 75%` overall) and `pip-audit` vulnerability scan in CI.

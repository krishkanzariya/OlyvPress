# OlyvPress Engineering Devlog

> **Note on History Reconstruction:** Prior to 2027-01-01, no Git repository existed. Entries for 2027-01-01 are reconstructed from this session's verified tool outputs and files; future sessions will be recorded contemporaneously.

---

## 2027-01-01 — Project Setup, M1 Exchange Implementation, and Closure Prep

### What We Worked On
1. **Repository & Tooling Setup:** Created Python 3.12 `src/` layout (`olyvpress`), configured `pyproject.toml` (`pytest`, `hypothesis`, `ruff`, `mypy --strict`), `.gitignore`, `README.md`, and `.github/workflows/ci.yml`.
2. **Initial Limit Order Book (`src/olyvpress/book/`):** Implemented integer-tick `OrderBook` with limit/market orders, price-time priority, partial fills, `cancel()`, and Hypothesis conservation tests.
3. **Context Alignment & Review:** Saved `OLYVPRESS_CONTEXT.md` to `docs/CONTEXT.md`, updated `AGENTS.md`, reviewed the initial book against Section 5, and confirmed via a temporary mutation test that `test_sweeping_several_price_levels_at_resting_price` catches incoming-price execution bugs.
4. **M1 Full Exchange Features:**
   - Added `owner_id` to `OrderBook.submit()`, `Order`, and `Trade`.
   - Added `modify(order_id, quantity, price)` with reduce-only FIFO priority retention and priority loss + immediate re-matching on price change or quantity increase.
   - Added self-trade prevention (STP) cancelling the incoming remainder while preserving earlier fills and leaving the resting order untouched.
   - Added immutable `ExchangeEvent` log (`events()`) and L1/L2 `MarketDataSnapshot` (`market_data()`).
   - Built independent list-based `ReferenceMatcher` and Hypothesis differential tests (`tests/book/reference_matcher.py`, `tests/book/test_order_book_properties.py`).
   - Added `pytest-cov` (separate ≥90% book / ≥75% overall branch coverage checks) and `pip-audit` to `pyproject.toml` and `.github/workflows/ci.yml`.
5. **M1 Closure Hardening:**
   - Documented independent 1-based `Trade.sequence` vs `ExchangeEvent.sequence` counters in `docs/adr/0001-m1-exchange-interface.md` and `src/olyvpress/book/types.py`.
   - Added `test_order_id_cannot_be_reused_after_terminal_states` covering cancel, full fill, market discard, and STP.
   - Expanded `.gitignore` and initialized Git (`git init -b main`).

### Files and Components Changed
- `AGENTS.md`, `README.md`, `.gitignore`, `pyproject.toml`, `.github/workflows/ci.yml`
- `docs/CONTEXT.md`, `docs/adr/0001-m1-exchange-interface.md`
- `src/olyvpress/__init__.py`, `src/olyvpress/py.typed`
- `src/olyvpress/book/__init__.py`, `src/olyvpress/book/types.py`, `src/olyvpress/book/order_book.py`
- `tests/__init__.py`, `tests/test_import.py`, `tests/book/__init__.py`, `tests/book/reference_matcher.py`, `tests/book/test_order_book.py`, `tests/book/test_order_book_properties.py`

### Problems Encountered & Resolutions
- **`python3.12 -m venv` failed (`ensurepip` missing):** Created `.venv` with `uv venv --python 3.12 .venv` and `uv pip install -p .venv/bin/python -e ".[dev]"`.
- **Test package import error (`No module named 'tests.book.reference_matcher'`):** Added `tests/__init__.py`, `tests/book/__init__.py`, and used relative import `from .reference_matcher import ReferenceMatcher`.
- **Ruff E501 / import sorting:** Wrapped long docstring/comments and formatted with `ruff format .` and `ruff check --fix .`.

### Tests & Checks Performed (Local)
- `ruff check .` → `All checks passed!`
- `ruff format --check .` → `15 files already formatted`
- `mypy src` → `Success: no issues found in 4 source files`
- `pytest --cov=olyvpress.book --cov-branch --cov-report=term-missing --cov-fail-under=90 tests/book` → `13 passed`, `97.46%` coverage
- `pytest --cov=olyvpress --cov-branch --cov-report=term-missing --cov-fail-under=75` → `14 passed`, `97.46%` coverage
- `pip-audit` → `No known vulnerabilities found` (skips local `olyvpress 0.1.0`)

### Remaining Work
- Configure `git config user.name` / `user.email`, commit, add GitHub remote, push `main`, verify CI remotely, and tag `v0.1.0-m1-complete`.

---

## 2027-01-01 (Session 2) — M2 Simulation Kernel, Regimes, and Agents

### What We Worked On
- Authored [docs/adr/0002-m2-simulation-and-agents.md](file:///home/krishkanzariya/Desktop/OlyvPress/docs/adr/0002-m2-simulation-and-agents.md) defining M2 event ordering (`(time, priority, sequence)`), versioned historical snapshots (`<= t - L_md`), order arrival latency (`t + L_ord`), `RegimeWindow` intervals, SHA-256 component seed derivation, and structured `SimPayload` logs.
- Implemented `src/olyvpress/sim/` (`types.py`, `rng.py`, `fundamental.py`, `kernel.py`, `__init__.py`) and `src/olyvpress/agents/` (`base.py`, `noise.py`, `informed.py`, `__init__.py`).
- Wrote tests in `tests/sim/` (`test_fundamental.py`, `test_kernel.py`) and `tests/agents/` (`test_agents.py`) covering latency isolation, zero-latency conflicts, RNG stream isolation, `V(t) >= 1` clamping, and multi-agent deterministic replay.

### Problems Encountered & Resolutions
- **Circular import between `olyvpress.sim.kernel` and `olyvpress.agents.base`:** Resolved using `from __future__ import annotations` and `if TYPE_CHECKING:` for `Agent` in `kernel.py`.

### Tests & Checks Performed (Local)
- `.venv/bin/ruff check .` → `All checks passed!`
- `.venv/bin/ruff format --check .` → `36 files already formatted`
- `.venv/bin/mypy src` → `Success: no issues found in 13 source files`
- `.venv/bin/pytest --cov=olyvpress.book --cov-branch --cov-fail-under=90 tests/book` → `13 passed`, `97.46%`
- `.venv/bin/pytest --cov=olyvpress --cov-branch --cov-fail-under=75` → `23 passed`, `94.92%`

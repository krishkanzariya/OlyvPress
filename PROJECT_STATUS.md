# OlyvPress Project Status

**Last Updated:** 2027-01-01

## Current Milestone and Phase
- **Current Milestone:** M2 — Simulation Kernel, Latency, Regimes, Noise & Informed Agents
- **Phase:** M2 complete (locally verified and CI-verified on GitHub Actions; ready for M3 planning)

## Completed Tasks (Locally Verified)
- **M1 Exchange Core (`src/olyvpress/book/`):** Complete and CI-verified (`v0.1.0-m1-complete`).
- **M2 Simulation & Agents (`src/olyvpress/sim/`, `src/olyvpress/agents/`):**
  - ADR recorded in `docs/adr/0002-m2-simulation-and-agents.md`.
  - Validated configs (`LatencyConfig`, `RegimeParams`, `RegimeWindow`, `FundamentalConfig`, `SimulationConfig`, `AgentSpec`).
  - Deterministic SHA-256 component seed derivation (`derive_seed`, no `hash()`).
  - `FundamentalProcess` with `CALM`/`VOLATILE`/`SHOCK` windows and `>= 1` tick clamping.
  - `SimulationKernel` with `(time, priority, sequence)` virtual clock, versioned historical market-data & private `own_orders` snapshots (`<= t - L_md`), order arrival latency (`t + L_ord`), and structured `SimPayload` event log.
  - `NoiseTrader` and `InformedTrader` with agent-namespaced order IDs (`f"{agent_id}:{seq}"`).
  - Unit & replay tests in `tests/sim/` and `tests/agents/` (`23 passed`, `94.92%` overall branch coverage).

## In-Progress Tasks
- None (M1 closed; ready to begin M2 planning upon approval).

## Pending Tasks
- **M2 (Weeks 4–5):** Discrete-event simulation kernel (virtual clock, sequence tie-breaking), configurable latency, hidden fundamental value regimes (calm/volatile/shock), noise and informed agents, deterministic replay tests.
- **M3–M7:** Accounting & risk metrics (M3), market-making strategies (M4), experiment runner & study (M5), replay dashboard & Docker (M6), final docs & v1.0 release (M7).

## Known Blockers
- None.

## Latest Test and Quality-Check Results (Local & Remote CI)
| Check | Scope | Result | Status |
|---|---|---|---|
| `.venv/bin/ruff check .` | Entire repo | `All checks passed!` | Locally & CI-verified |
| `.venv/bin/ruff format --check .` | 15 files | `15 files already formatted` | Locally & CI-verified |
| `.venv/bin/mypy src` | 4 source files (`strict = true`) | `Success: no issues found` | Locally & CI-verified |
| `.venv/bin/pytest --cov=olyvpress.book --cov-branch --cov-fail-under=90 tests/book` | 13 tests | `13 passed`, `97.46%` branch coverage | Locally & CI-verified |
| `.venv/bin/pytest --cov=olyvpress --cov-branch --cov-fail-under=75` | 23 tests | `23 passed`, `94.92%` branch coverage | Locally & CI-verified |
| `.venv/bin/pip-audit` | Installed environment | `No known vulnerabilities found` (skips local `olyvpress`) | Locally & CI-verified |
| GitHub Actions CI (`53119278525`) | `.github/workflows/ci.yml` on `main` (`d0d7c6c`) | `success` in 26s | **CI-verified** |

## Next Three Recommended Actions
1. Review M1 implementation and `docs/engineering/LEARNINGS.md` before starting M2.
2. Propose and approve the M2 detailed task plan (simulation kernel, virtual clock, regimes, noise & informed agents).
3. Consider updating `actions/checkout@v4` / `actions/setup-python@v5` in `.github/workflows/ci.yml` when convenient (GitHub Actions noted Node 20 deprecation).

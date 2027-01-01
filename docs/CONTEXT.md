# OlyvPress: project context for the coding agent

Read this whole file before planning. Save it as `docs/CONTEXT.md`, and make `AGENTS.md` say to read it before every task. Where this file differs from older instructions, this file wins.

## 1. What we are building
An event-driven financial exchange simulator with trading agents and market-making research. Solo student developer, 16 weeks, 15-20 hours a week. Internship portfolio quality. Educational only: no real brokers, no real money.

**Research question:** does inventory-aware quoting beat fixed-spread quoting on risk-adjusted P&L and inventory risk, across volatility regimes and levels of informed order flow? A negative answer is a valid result.

The exchange and the research are the core. CI/CD, deployment and monitoring stay small (about 8% of effort). This must not become a DevOps project.

## 2. Current state (1 January 2027)
- Done: project setup (pytest, Hypothesis, Ruff, strict mypy, GitHub Actions).
- Built, not yet human-reviewed: `src/olyvpress/book/` with limit and market orders, price-time priority, partial fills, cancel. 11 tests pass locally.

## 3. How you must work
1. First reply: propose a plan for all milestones and detailed tasks for the next one only. Write no code until approved.
2. One milestone at a time, in small commits. Stop at the end of each for human review.
3. Write tests with or before the code. Never weaken, skip or delete a test to make it pass.
4. No new dependency, no change to a public interface and no architecture change without asking and recording a short decision record in `docs/adr/`.
5. Report the commands you ran and their real output. Never invent performance figures or results.
6. Never backdate commits.
7. At the end of each milestone, explain the key logic in plain words and list known limitations, so the developer can defend it in an interview.

## 4. Fixed engineering rules
- Python 3.12. Prices (in ticks), quantities and fees in money units are integers. Floats are allowed only in analytics and strategy maths.
- The core (book, simulation, agents, accounting) has no web or database imports.
- Single-process discrete-event simulation with a virtual clock. No wall-clock time in the core. Ties in event time are broken by a sequence number.
- All randomness comes from seeded generators passed in, one independent stream per component.
- Same code, config and seed must give an identical event log.
- Agents see only delayed public market data and their own orders. Only the informed trader gets a noisy view of the hidden fundamental value. No agent sees future events.
- No Redis, message broker or microservices. Propose storage (files, SQLite or PostgreSQL), API and UI choices with reasons before building them.

## 5. Required behaviour

### Exchange
- Every order has an owner (agent ID).
- Modify: reducing quantity keeps priority. Changing price or increasing quantity loses it and may match at once.
- Self-trade prevention: when the incoming order would match the same owner's resting order, cancel the incoming remainder and report why.
- Trades execute at the resting order's price. An unfilled market remainder is discarded.
- Rejected orders change nothing.
- Invariants: book never crossed after matching; quantity and cash conserved, fees included.

### Simulation and agents
- Configurable latency between an agent deciding and the exchange receiving.
- Hidden fundamental value process with calm, volatile and shock regimes.
- Essential agents: noise trader (random and retail behaviour), informed trader, fixed-spread market maker, inventory-skewed market maker.
- Later: Avellaneda-Stoikov market maker, momentum, mean reversion.

### Accounting and risk
- Cash, position, average cost, realised and unrealised P&L, maker and taker fees.
- Equity = cash + position x mid price. Define what happens when one side of the book is empty.
- Position and inventory limits checked before an order reaches the book, counting open orders.
- Maximum drawdown (in money units), Sharpe and Sortino on fixed time intervals, historical VaR and Expected Shortfall. State interval and confidence level with every figure.
- Slippage measured against the mid price at decision time.

### Avellaneda-Stoikov
- Reservation price: r = s - q * gamma * sigma^2 * (T - t)
- Total spread: gamma * sigma^2 * (T - t) + (2 / gamma) * ln(1 + gamma / k)
- Quotes: r minus and plus half the spread; round bid down and ask up to ticks.
- s = mid price, q = inventory, gamma = risk aversion. Keep the units of sigma, time and price consistent.
- Estimate A and k in fill intensity lambda(d) = A * exp(-k * d) from simulation data, plot the fit and report where it fails. The model assumes an outside mid price, which our order book does not guarantee.

### Research protocol
- Before comparing strategies, check that spread, depth and returns behave sensibly, and document the assumptions.
- Fix metrics and scenarios in advance. Tune on one set of seeds, evaluate once on held-out seeds and scenarios.
- Compare strategies on the same seeds, with confidence intervals. Report mean and spread of P&L, mean absolute inventory and drawdown.
- One command regenerates every table and chart. Each result records code version, config and seed.
- Never claim real-world profitability.

## 6. Milestones
Dates assume light work until GATE ends; the 16-week build starts 22 February 2027.

| # | Weeks | Deliverable | Done when |
|---|---|---|---|
| M1 | 1-3 | Complete exchange: owners, modify, self-trade prevention, event log, market data | Tests compare against a simple slow reference matcher |
| M2 | 4-5 | Simulation kernel, latency, regimes, noise and informed agents | Replay test gives an identical log |
| M3 | 6-7 | Accounting, limits, risk metrics | Hand-worked P&L examples match; conservation tests pass |
| M4 | 8-9 | Fixed-spread, inventory-skewed and Avellaneda-Stoikov market makers | Each has behaviour tests and documented parameters |
| M5 | 10-12 | Experiment runner, calibration, main study, write-up of findings | One command reproduces the results |
| M6 | 13-14 | Replay dashboard: book, depth, price, volume, trades, inventory, comparison; Docker; public demo | Demo is public, inputs validated, run sizes capped, rollback documented |
| M7 | 15-16 | Documentation, technical report, demo video, release v1.0 | A new user runs a sample in 10 minutes |

Momentum and mean-reversion agents are added only if M5 is on time. Cut them first if late.

**Stretch only:** pairs trading, arbitrage, statistical arbitrage, historical data, C++ core.

## 7. Quality targets
- At least 90% branch coverage on book and accounting, 75% overall, checked in CI from M1.
- Unit, property-based, integration, deterministic replay and (from M6) API and end-to-end tests.
- Aim for 10,000 order events per second on one core. This is a target to measure, not a claim.
- Dependency vulnerability scan in CI. No secrets in Git.
- Documentation: README, architecture, API, testing, deployment, decision records, known limitations.

## 8. Your first task
Do not add features yet.
1. Review the existing order book against section 5 and list bugs, gaps and weak tests.
2. Temporarily make trades execute at the incoming order's price, confirm a test fails, then restore it.
3. Propose the M1 task plan, including how owner IDs and modify change the public interface.
4. Wait for approval.

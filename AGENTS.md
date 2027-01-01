# OlyvPress
An event-driven exchange simulator for market-making research.
Python package name: olyvpress.
Educational only: no real brokers or money.

## Current stage
A single-instrument limit order book. Agents, accounting, API, database
and UI come later. Do not build them.

## Rules
- Read `docs/CONTEXT.md` completely before every task. Where `docs/CONTEXT.md` differs from older instructions, `docs/CONTEXT.md` wins.
- Do only the task I give. Ask if something is unclear.
- Show a short plan and wait for approval before editing files.
- Correctness before performance. Integer prices and quantities.
- The core has no web or database dependencies, and is deterministic.
- Every behaviour needs a test. Never weaken or delete a test to pass.
- No new dependency without asking.
- Report the commands you ran and their real output.

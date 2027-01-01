# OlyvPress

An educational event-driven exchange simulator for market-making research.

## Setup

Create and activate a Python 3.12 virtual environment, then install the package with development dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Checks

Run the linter, formatter check, type checker, and test suite:

```bash
ruff check .
ruff format --check .
mypy src
pytest
```

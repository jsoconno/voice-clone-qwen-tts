PYTHON   := python3
VENV     := .venv
VENV_BIN := $(VENV)/bin
PIP      := $(VENV_BIN)/pip

# ── Setup ─────────────────────────────────────────────────────────────────────

.PHONY: install clean reinstall

## Install all dependencies (Python + API + web UI)
install:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements-dev.txt
	$(PIP) install ".[transcribe,dev]"
	$(PIP) install -r api/requirements.txt
	cd web && npm install
	@echo ""
	@echo "✓ Done. Run 'make up' to start."

## Reinstall only the Python package (fast, after editing source code)
reinstall:
	$(PIP) install ".[transcribe,dev]"

## Remove the virtual environment and build artefacts
clean:
	rm -rf $(VENV) __pycache__ .pytest_cache dist *.egg-info src/*.egg-info

# ── Run ───────────────────────────────────────────────────────────────────────

.PHONY: up down

## Start the API server and web UI together (Ctrl-C to stop both)
up:
	@echo "Starting API on http://localhost:8000 and UI on http://localhost:3000 ..."
	@trap 'kill %1 %2 2>/dev/null; exit 0' INT TERM; \
	$(VENV_BIN)/uvicorn api.server:app --reload --host 0.0.0.0 --port 8000 & \
	(cd web && npm run dev) & \
	wait

## Stop any running API or web UI processes (by port)
down:
	@lsof -ti:8000 | xargs kill -9 2>/dev/null || true
	@lsof -ti:3000 | xargs kill -9 2>/dev/null || true
	@echo "Stopped."

# ── Quality ───────────────────────────────────────────────────────────────────

.PHONY: lint fmt test

lint:
	$(VENV_BIN)/ruff check src/ api/

fmt:
	$(VENV_BIN)/black src/ api/

test:
	$(VENV_BIN)/pytest

# ── Help ──────────────────────────────────────────────────────────────────────

.PHONY: help
help:
	@echo ""
	@echo "Usage: make <target>"
	@echo ""
	@echo "  make install    Set up everything (Python venv + API deps + web UI deps)"
	@echo "  make up         Start API (:8000) and UI (:3000) — Ctrl-C to stop both"
	@echo "  make down       Kill any running API or UI processes"
	@echo "  make reinstall  Reinstall Python package only (after editing source code)"
	@echo "  make clean      Remove venv and build artefacts"
	@echo ""
	@echo "  make lint       Run ruff linter"
	@echo "  make fmt        Run black formatter"
	@echo "  make test       Run pytest"
	@echo ""

.DEFAULT_GOAL := help

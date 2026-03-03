PYTHON    := python3
VENV      := .venv
VENV_BIN  := $(VENV)/bin
PIP       := $(VENV_BIN)/pip
TTS       := $(VENV_BIN)/tts

# Default reference audio
REF_AUDIO ?= audio/trump-ref.wav

# ── Setup ────────────────────────────────────────────────────────────────────

.PHONY: venv install install-dev clean

## Create the virtual environment
venv:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip

## Install core dependencies into the venv and register the `tts` command
install: venv
	$(PIP) install -r requirements.txt
	$(PIP) install .
	@echo ""
	@echo "✓ Done. Activate with: source $(VENV)/bin/activate"
	@echo "   Re-run 'make install' after any code changes."

## Install core + dev + Whisper dependencies (recommended)
install-dev: venv
	$(PIP) install -r requirements-dev.txt
	$(PIP) install ".[transcribe,dev]"
	@echo ""
	@echo "✓ Done. Activate with: source $(VENV)/bin/activate"
	@echo "   Re-run 'make install-dev' after any code changes."

## Install API server dependencies (FastAPI + uvicorn)
install-api: venv
	$(PIP) install -r api/requirements.txt

## Reinstall only this package (fast — after editing source code)
reinstall:
	$(PIP) install ".[transcribe,dev]"

## Remove the virtual environment and compiled artefacts
clean:
	rm -rf $(VENV) __pycache__ .pytest_cache dist *.egg-info src/*.egg-info

# ── API server ────────────────────────────────────────────────────────────────

.PHONY: api

## Start the FastAPI server (http://localhost:8000)
## Run this in a separate terminal before using the web UI.
##   make api
api:
	$(VENV_BIN)/uvicorn api.server:app --reload --host 0.0.0.0 --port 8000

# ── Web UI ────────────────────────────────────────────────────────────────────

.PHONY: web-install web

## Install Next.js dependencies
web-install:
	cd web && npm install

## Start the Next.js dev server (http://localhost:3000)
## Run this in a separate terminal alongside `make api`.
##   make web
web:
	cd web && npm run dev

# ── Voice cloning ────────────────────────────────────────────────────────────

.PHONY: download-ref transcribe clone speak

## Download a reference clip from the Trump speech HuggingFace dataset.
## Saves audio/trump-ref.wav and audio/trump-ref.txt (transcript).
##   make download-ref
##   make download-ref MIN_DUR=15 MAX_DUR=25
##   make download-ref ROW=42          (pick a specific row by index)
download-ref:
	$(PIP) install -q huggingface_hub pyarrow
	$(VENV_BIN)/python scripts/download_ref.py \
		--out-audio audio/trump-ref.wav \
		--out-text  audio/trump-ref.txt \
		$(if $(MIN_DUR),--min-dur $(MIN_DUR)) \
		$(if $(MAX_DUR),--max-dur $(MAX_DUR)) \
		$(if $(ROW),--row $(ROW))

## Transcribe the reference audio (REF_AUDIO=audio/simple-voice.wav)
##   make transcribe
##   make transcribe REF_AUDIO=audio/my-voice.wav
transcribe:
	$(TTS) transcribe $(REF_AUDIO)

## Clone a voice and synthesise new speech.
## Required vars: TEXT or TEXT_FILE, OUT  (REF_AUDIO defaults to audio/simple-voice.wav)
##   make clone TEXT="Hello world" OUT=output/hello.wav
##   make clone TEXT_FILE=/tmp/text.txt OUT=output/out.wav   (avoids shell quoting issues)
clone:
	@test -n "$(TEXT)$(TEXT_FILE)" || (echo "❌  Set TEXT= or TEXT_FILE= and OUT=" && exit 1)
	@test -n "$(OUT)" || (echo "❌  Set OUT=" && exit 1)
	mkdir -p $$(dirname $(OUT))
	$(TTS) clone \
		--ref-audio $(REF_AUDIO) \
		--auto-transcribe \
		$(if $(TEXT_FILE),--text-file $(TEXT_FILE),--text "$(TEXT)") \
		--language English \
		$(if $(SPEED),--speed $(SPEED)) \
		--out $(OUT)

## Generate all input/*.txt files → output/*.wav
##   make generate
##   make generate SPEED=0.85
generate:
	@mkdir -p output
	@for f in input/*.txt; do \
		name=$$(basename "$$f" .txt); \
		out="output/$$name.wav"; \
		echo "▶ $$f → $$out"; \
		$(TTS) clone \
			--ref-audio $(REF_AUDIO) \
			--auto-transcribe \
			--text-file "$$f" \
			--language English \
			$(if $(SPEED),--speed $(SPEED)) \
			--out "$$out"; \
	done
	@echo "\n✓ Done. Output files in output/"

## Generate a single input file → output/<name>.wav
##   make generate-one NAME=joe-buildings
##   make generate-one NAME=joe-buildings SPEED=0.85
generate-one:
	@test -n "$(NAME)" || (echo "❌  Set NAME= e.g. make generate-one NAME=joe-buildings" && exit 1)
	@test -f "input/$(NAME).txt" || (echo "❌  input/$(NAME).txt not found" && exit 1)
	@mkdir -p output
	$(TTS) clone \
		--ref-audio $(REF_AUDIO) \
		--auto-transcribe \
		--text-file input/$(NAME).txt \
		--language English \
		$(if $(SPEED),--speed $(SPEED)) \
		--out output/$(NAME).wav
	@echo "✓ output/$(NAME).wav"

## Standard TTS (no voice cloning).
## Required vars: TEXT, OUT
##   make speak TEXT="Hello world" OUT=output/hello.wav
speak:
	@test -n "$(TEXT)" || (echo "❌  Set TEXT= e.g. make speak TEXT='Hello' OUT=output/out.wav" && exit 1)
	@test -n "$(OUT)"  || (echo "❌  Set OUT= e.g. make speak TEXT='Hello' OUT=output/out.wav" && exit 1)
	mkdir -p $$(dirname $(OUT))
	$(TTS) speak --text "$(TEXT)" --language English --out $(OUT)

# ── Quality ──────────────────────────────────────────────────────────────────

.PHONY: lint fmt test

lint:
	$(VENV_BIN)/ruff check src/

fmt:
	$(VENV_BIN)/black src/

test:
	$(VENV_BIN)/pytest

# ── Help ─────────────────────────────────────────────────────────────────────

.PHONY: help
help:
	@echo ""
	@echo "Usage: make <target> [VAR=value ...]"
	@echo ""
	@echo "Setup"
	@echo "  make install        Create venv and install core deps"
	@echo "  make install-dev    Create venv and install all deps (+ Whisper, dev tools)"
	@echo "  make install-api    Install FastAPI server deps"
	@echo "  make web-install    Install Next.js UI deps"
	@echo "  make reinstall      Reinstall this package only (fast, after code changes)"
	@echo "  make clean          Remove venv and build artefacts"
	@echo ""
	@echo "Web UI + API"
	@echo "  make api            Start FastAPI server on :8000  (run in a separate terminal)"
	@echo "  make web            Start Next.js UI on :3000      (run in a separate terminal)"
	@echo ""
	@echo "Voice cloning"
	@echo "  make download-ref [MIN_DUR=10] [MAX_DUR=20] [ROW=N]"
	@echo "                              Download reference audio from HuggingFace dataset"
	@echo "  make transcribe [REF_AUDIO=...]          Print transcript of reference audio"
	@echo "  make generate [SPEED=0.85]               Generate all input/*.txt → output/*.wav"
	@echo "  make generate-one NAME=foo [SPEED=0.85]  Generate a single input/foo.txt"
	@echo "  make clone TEXT_FILE=input/foo.txt OUT=output/foo.wav   Clone one file (custom out)"
	@echo "  make speak TEXT='...' OUT=output/out.wav Standard TTS (no reference voice)"
	@echo ""
	@echo "Quality"
	@echo "  make lint           Run ruff linter"
	@echo "  make fmt            Run black formatter"
	@echo "  make test           Run pytest"
	@echo ""
	@echo "Variables"
	@echo "  REF_AUDIO   Path to reference wav  (default: audio/simple-voice.wav)"
	@echo "  TEXT        Text to synthesise      (required for clone / speak)"
	@echo "  OUT         Output wav path         (required for clone / speak)"
	@echo "  SPEED       Tempo multiplier          (default: 1.0, e.g. 0.85 = slower)"
	@echo "  MIN_DUR     Min clip duration in s  (default: 10, for download-ref)"
	@echo "  MAX_DUR     Max clip duration in s  (default: 20, for download-ref)"
	@echo "  ROW         Specific dataset row    (optional, for download-ref)"
	@echo ""

.DEFAULT_GOAL := help

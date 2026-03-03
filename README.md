# Voice Clone — Qwen3-TTS

Clone any voice from a short audio sample using [Qwen3-TTS](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base) — an open-weight model from Alibaba that runs entirely on your machine. No API keys, no cloud, no training required.

Give it a 10–20 second reference recording, type some text, and get a `.wav` back in that voice. Everything runs locally on Apple Silicon via a browser UI.

---

## How It Works

The model takes three inputs: a reference audio clip, its transcript (what was said), and the new text to synthesise. It encodes the speaker's voice characteristics from the reference and applies them to the new output in a single inference pass.

Two model sizes are available:

| Model | Disk | Speed (M-series) | Quality |
|---|---|---|---|
| `Qwen3-TTS-12Hz-0.6B-Base` | ~1.8 GB | ~10–20s / clip | Good |
| `Qwen3-TTS-12Hz-1.7B-Base` | ~4 GB | ~30–60s / clip | Better |

Both models are downloaded on first use and cached locally. Switching between them in the UI is instant after the initial load.

> **Note on Apple Silicon:** PyTorch's MPS backend doesn't support `float16` for this model — it causes NaN errors during sampling. Both models run in `float32`, which is slower than `bfloat16` on CUDA but numerically stable.

---

## Requirements

```bash
brew install ffmpeg sox
```

- Python 3.9+
- Node.js 18+
- ffmpeg (audio decoding, speed and pitch post-processing)
- sox (required by the qwen-tts tokenizer)

---

## Setup

```bash
make install
```

Creates a `.venv`, installs all Python dependencies (including Whisper for local transcription), installs FastAPI server deps, and runs `npm install` for the web UI. Run once.

---

## Running

```bash
make up
```

Starts the API server on `:8000` and the Next.js UI on `:3000` in a single terminal. **Ctrl-C stops both.**

Then open **http://localhost:3000**.

```bash
make down   # force-kill by port if Ctrl-C isn't enough
```

---

## Using the UI

**1. Drop a voice** — drag any audio file onto the left panel (or click to browse). You can play it back directly in the panel to verify it loaded correctly.

**2. Transcribe** — click "Auto-Transcribe" to run Whisper locally and populate the transcript field. Edit it if needed — it must match exactly what is spoken. Accuracy here directly affects cloning quality.

**3. Write your script** — type in the large right-hand panel.

**4. Pick a model** — toggle `0.6B` / `1.7B` in the top bar.

**5. Adjust settings** — open the slide-in settings panel for finer control:

| Setting | What it does |
|---|---|
| Speed | Post-process tempo via ffmpeg `atempo` (0.5× – 1.5×), pitch preserved |
| Pitch | Shift ±6 semitones via ffmpeg `asetrate + aresample`, speed preserved |
| Expressiveness | Generation temperature — lower = flatter delivery, higher = more variation |
| Language | English, Chinese, Japanese, Korean, German, French, Russian, Portuguese, Spanish, Italian |
| Cloning Mode | *Full Clone* uses transcript + voice (best quality). *Voice Only* uses speaker timbre only — no transcript needed |
| Seed | Set for reproducible output |

**6. Generate** — hit Generate. An audio player appears when ready with a WAV download.

---

## Architecture

The project is a thin web layer over a local Python inference pipeline:

```
Browser (localhost:3000)
    ↕  HTTP / FormData
FastAPI server (localhost:8000)
    ↕  Python function calls
voiceclone_qwen (model.py + audio.py)
    ↕  PyTorch / ffmpeg
Qwen3-TTS (local model cache)
```

**API endpoints:**
- `POST /api/transcribe` — accepts a WAV, returns a Whisper transcript
- `POST /api/clone` — accepts reference audio + generation params, returns a WAV
- `GET /api/models` — lists available models and which are currently loaded

**Frontend:** single-page Next.js 16 app with a two-panel layout (reference voice left, script right), a slide-in settings panel, and a bottom bar with the generate button and output player.

---

## Project Structure

```
trump-voice-clone-qwen-tts/
├── src/voiceclone_qwen/
│   ├── model.py        # Qwen3-TTS wrapper — device/dtype selection, generation params
│   └── audio.py        # Audio I/O, Whisper transcription, speed and pitch adjustment
├── api/
│   ├── server.py       # FastAPI server
│   └── requirements.txt
├── web/
│   ├── app/
│   │   ├── page.tsx    # Single-page UI
│   │   └── layout.tsx
│   └── components/ui/  # shadcn/ui components
├── Makefile
├── pyproject.toml
└── requirements-dev.txt
```

---

## Troubleshooting

**`ffmpeg not found`**
```bash
brew install ffmpeg
```

**Model download fails** — check your connection and ensure 2–4 GB free disk space. Models are cached by HuggingFace after first download.

**UI shows a network error** — `make up` must be running. The UI calls `localhost:8000`; if the API isn't up, all requests fail.

**Poor cloning quality** — verify the transcript matches the audio exactly, use a clean 10–20s recording, and try the 1.7B model.

---

## Stack

| | |
|---|---|
| Model | Qwen3-TTS (0.6B or 1.7B) via `qwen-tts` |
| GPU backend | PyTorch MPS (Apple Silicon) |
| Transcription | OpenAI Whisper (local, `base` model) |
| Audio post-processing | ffmpeg (speed, pitch), sox (tokenizer dep) |
| Backend API | FastAPI + uvicorn |
| Frontend | Next.js 16 · TypeScript · Tailwind CSS · shadcn/ui |

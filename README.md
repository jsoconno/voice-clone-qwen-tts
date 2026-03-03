# Voice Clone — Qwen3-TTS

Zero-shot voice cloning and text-to-speech on Apple Silicon (and CUDA/CPU) using
[Qwen3-TTS](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base). Provide a
short reference recording and the model synthesises new speech in that voice —
no training required.

## Requirements

| Requirement | Notes |
|---|---|
| macOS (Apple Silicon or Intel) | MPS auto-selected on M1/M2/M3; CUDA on Linux/Windows |
| Python 3.9+ | Tested on 3.11 via pyenv |
| [ffmpeg](https://ffmpeg.org/) | Required for Whisper audio decoding |
| [sox](http://sox.sourceforge.net/) | Required by the qwen-tts audio tokenizer |
| ~2 GB disk space | Qwen3-TTS model cache (downloaded once on first run) |
| ~140 MB disk space | Whisper `base` model (downloaded once on first run) |

Install system dependencies via Homebrew:

```bash
brew install ffmpeg sox
```

## Setup

```bash
# 1. Create a virtual environment and install everything
make install-dev

# 2. Activate the venv
source .venv/bin/activate
```

`make install-dev` installs:
- `qwen-tts` — the Qwen3-TTS inference library
- `openai-whisper` — for auto-transcribing reference audio
- `librosa`, `soundfile`, `torch`, and other audio/ML deps
- Dev tools: `pytest`, `black`, `ruff`

> After editing source code, run `make reinstall` to pick up your changes.

## Quick Start

### 1. Check your reference audio transcript

```bash
make transcribe
# or with a custom file:
make transcribe REF_AUDIO=audio/my-voice.wav
```

Whisper transcribes `audio/simple-voice.wav` and prints the result. Read it
carefully — the transcript must match the audio exactly for best cloning quality.

### 2. Clone the voice

```bash
make clone \
  TEXT="Believe me, nobody builds walls better than me. Nobody." \
  OUT=output/cloned.wav
```

On first run the Qwen3-TTS model (~1–2 GB) downloads automatically. Subsequent
runs are much faster.

### 3. Listen to the result

Open `output/cloned.wav` in QuickTime or any audio player.

---

## Make Targets

```
make install        Create venv, install core deps only
make install-dev    Create venv, install all deps (recommended)
make reinstall      Reinstall this package only (fast, after code changes)
make clean          Remove venv and build artefacts

make transcribe     Transcribe the reference audio via Whisper
make clone          Clone a voice and synthesise new speech
make speak          Standard TTS (no voice cloning)

make lint           Run ruff linter
make fmt            Run black formatter
make test           Run pytest
make help           Show all targets and variables
```

### Variables

| Variable | Default | Description |
|---|---|---|
| `REF_AUDIO` | `audio/simple-voice.wav` | Reference audio file for cloning |
| `TEXT` | _(required)_ | Text to synthesise |
| `OUT` | _(required)_ | Output wav file path |
| `LANGUAGE` | `English` | Output language |

### Examples

```bash
# Use a different reference audio
make clone REF_AUDIO=audio/other.wav TEXT="Hello world" OUT=output/out.wav

# Standard TTS (no reference voice)
make speak TEXT="Hello world" OUT=output/hello.wav

# Save the transcript to a file for manual editing
.venv/bin/tts transcribe audio/simple-voice.wav --out audio/simple-voice.txt

# Then pass it explicitly instead of re-running Whisper every time
.venv/bin/tts clone \
  --ref-audio audio/simple-voice.wav \
  --ref-text audio/simple-voice.txt \
  --text "Some new text" \
  --out output/cloned.wav
```

---

## CLI Reference

### `tts speak` — Standard TTS

```bash
tts speak --text "Your text here" --out output.wav [--language English] [--speaker-id 0]
```

### `tts clone` — Voice Cloning

```bash
tts clone \
  --ref-audio reference.wav \
  --text "Text to synthesise" \
  --out output.wav \
  [--ref-text transcript.txt | --ref-text-inline "exact words"] \
  [--auto-transcribe] \
  [--language English]
```

Transcript resolution order: `--ref-text-inline` → `--ref-text <file>` → `--auto-transcribe`.

### `tts batch` — Batch Processing

```bash
tts batch \
  --input prompts.txt \
  --ref-audio reference.wav \
  --auto-transcribe \
  --out-dir outputs/
```

`prompts.txt` format — one prompt per line, lines starting with `#` are ignored:

```text
# My prompts
This is the first sentence to generate.
This is the second sentence.
```

### `tts transcribe` — Transcribe Audio

```bash
tts transcribe audio/reference.wav [--out transcript.txt] [--language English]
```

### Common flags (all subcommands)

| Flag | Description |
|---|---|
| `--model` | HuggingFace model name or local path |
| `--device mps\|cuda\|cpu` | Force a specific device (default: auto) |
| `--cache-dir` | Directory for the model cache |
| `-v` / `--verbose` | Enable debug logging |

---

## Reference Audio Tips

The quality of voice cloning depends heavily on the reference recording.

| ✅ Do | ❌ Avoid |
|---|---|
| 10–20 seconds of clear speech | Very short clips (< 3s) |
| Quiet room, no background noise | Music, echo, or reverb |
| Moderate volume (no clipping) | Clipping / distortion |
| A complete sentence or two | Single words |

---

## Project Structure

```
trump-voice-clone-qwen-tts/
├── src/voiceclone_qwen/
│   ├── __init__.py        # Package init
│   ├── model.py           # Qwen3-TTS model wrapper
│   ├── audio.py           # Audio processing & Whisper transcription
│   └── cli.py             # CLI (speak / clone / batch / transcribe)
├── audio/
│   └── simple-voice.wav   # Default reference audio
├── examples/
│   └── prompts.txt        # Example batch prompts
├── scripts/
│   ├── make_ref.py        # Reference audio validation helper
│   └── dataset_template.py
├── tests/
│   └── test_basic.py
├── Makefile               # All common tasks
├── pyproject.toml         # Package config (hatchling build)
├── requirements.txt       # Core deps
└── requirements-dev.txt   # Core + Whisper + dev tools
```

---

## Troubleshooting

### `ffmpeg not found`

```bash
brew install ffmpeg
```

### Model download fails

- Check your internet connection
- Ensure ~2 GB of free disk space
- Set a custom cache: `--cache-dir ~/models/`

### MPS errors on Apple Silicon

```bash
# Check MPS availability
python -c "import torch; print(torch.backends.mps.is_available())"

# Fall back to CPU
tts clone --device cpu ...
```

### Poor voice cloning quality

1. Run `make transcribe` and verify the transcript matches the audio exactly
2. Ensure reference audio is 10–20 seconds long
3. Re-record in a quieter environment if there is background noise

---

## Supported Languages

English, Chinese, Japanese, Korean, German, French, Russian, Portuguese, Spanish, Italian

Pass `--language <name>` or `LANGUAGE=<name>` to any command. Use `Auto` for automatic detection.

---

## Resources

- [Qwen3-TTS on Hugging Face](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base)
- [Qwen3-TTS Technical Report](https://huggingface.co/papers/2601.15621)
- [PyTorch MPS Backend](https://pytorch.org/docs/stable/notes/mps.html)

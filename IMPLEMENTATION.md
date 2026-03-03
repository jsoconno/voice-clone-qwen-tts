# Trump Voice Clone — What I Built

A local, zero-shot voice cloning pipeline that generates speech in a target voice from text input, with no API calls, no cloud compute, and no model training required.

---

## The Goal

I wanted to synthesise new speech in a specific voice by giving the system a short audio clip as a reference. Type some text in, get a `.wav` out that sounds like the reference speaker. The whole thing runs on my MacBook.

---

## How It Works

### Zero-Shot Voice Cloning

The key insight is that modern speech models can clone a voice without any fine-tuning. You give the model three things:

1. A **reference recording** — 10–20 seconds of clear speech
2. The **transcript** of that recording — exactly what was said
3. The **new text** you want synthesised

The model encodes the speaker's voice characteristics from the reference and applies them to the new output in a single inference pass. No training. No dataset. Just a short clip.

### The Model

I'm using [Qwen3-TTS](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base), an open-weight 0.6B parameter model from Alibaba's Qwen team (released January 2026). It uses a discrete codec architecture — it generates audio tokens at 12Hz rather than raw waveforms, with a separate decoder turning those tokens back into audio.

It's small enough (~1.8GB) to fit comfortably in memory and runs locally on Apple Silicon via PyTorch's MPS backend.

### The Reference Audio

I pulled reference audio from a publicly available Trump speech dataset on HuggingFace ([meoconxinhxan/trump-speech-dataset-tts](https://huggingface.co/datasets/meoconxinhxan/trump-speech-dataset-tts)) — 470 clips with pre-written transcripts. Having accurate transcripts matters a lot; the model uses them to align acoustic features with the audio, so errors there degrade cloning quality.

I bypassed the `datasets` library (which requires `torchcodec` for audio decoding in v4+) and read the Parquet files directly using `huggingface_hub` + `pyarrow`, decoding the raw audio bytes manually with `soundfile`.

### Auto-Transcription

If you bring your own reference audio without a transcript, I wired in OpenAI Whisper (`base` model) to auto-transcribe it locally. No API required.

```
tts transcribe audio/my-voice.wav --out audio/my-voice.txt
```

---

## A Hardware Problem I Had to Solve

Apple Silicon uses MPS (Metal Performance Shaders) as its GPU backend for PyTorch. Running the model in `float16` — which is standard on CUDA — causes `NaN`/`inf` errors during sampling on MPS:

```
probability tensor contains either inf, nan or element < 0
```

The fix: use `float32` on MPS instead. Slower, but numerically stable. The device and dtype are auto-selected based on what's available:

```python
_DEVICE_DTYPE = {
    "cuda": torch.bfloat16,
    "mps":  torch.float32,   # float16 causes NaN on MPS
    "cpu":  torch.float32,
}
```

---

## Controlling Cadence

The model doesn't expose a speed parameter, so I control pacing two ways:

**1. Text formatting**  
Ellipses (`...`), short sentences, and natural punctuation all affect how the model paces the output. This is the most authentic approach — the rhythm emerges from the language model's interpretation of the text.

**2. Post-processing with ffmpeg**  
After generation, I run the audio through ffmpeg's `atempo` filter, which adjusts playback speed without changing pitch:

```bash
ffmpeg -i input.wav -filter:a "atempo=0.85" output.wav
```

Values below 1.0 slow the speech down. Above 1.0 speeds it up. No chipmunk effect — pitch is preserved.

This is exposed as `--speed` in the CLI and `SPEED=` in the Makefile.

---

## The Workflow

I set up a Makefile so the day-to-day usage is just simple commands:

```
input/joe-buildings.txt
        ↓
make generate-one NAME=joe-buildings
        ↓
output/joe-buildings.wav
```

Under the hood that runs:

```
tts clone
  --ref-audio audio/trump-ref.wav
  --auto-transcribe
  --text-file input/joe-buildings.txt
  --speed 0.85
  --out output/joe-buildings.wav
```

Drop a `.txt` file in `input/`, run `make generate`, get a `.wav` in `output/`. Or use `make generate-one NAME=foo` to process a single file.

**Other useful targets:**

```
make install-dev        # Set up venv and install all dependencies
make download-ref       # Pull reference clip from HuggingFace
make transcribe         # Auto-transcribe reference audio with Whisper
make reinstall          # Pick up code changes without rebuilding the venv
```

---

## Stack

| Layer | Tool |
|---|---|
| Model | `qwen-tts` (Qwen3-TTS-12Hz-0.6B-Base) |
| GPU backend | PyTorch MPS (Apple Silicon) |
| Audio I/O | `soundfile`, `librosa` |
| Transcription | `openai-whisper` |
| Audio processing | `ffmpeg`, `sox` |
| Dataset access | `huggingface_hub`, `pyarrow` |
| Packaging | `hatchling` |

---

## Project Structure

```
trump-voice-clone-qwen-tts/
├── src/voiceclone_qwen/
│   ├── model.py        # Qwen3-TTS wrapper, device/dtype selection
│   ├── audio.py        # Load, save, validate, transcribe, speed adjust
│   └── cli.py          # CLI: speak / clone / batch / transcribe
├── scripts/
│   └── download_ref.py # Pull reference clip from HuggingFace dataset
├── input/              # Text files to synthesise
├── output/             # Generated wav files
├── audio/              # Reference recordings and transcripts
└── Makefile
```

---

## Limitations Worth Noting

- Generation takes ~10–30 seconds per clip on M-series chips (float32 on MPS is slower than bfloat16 on CUDA)
- Very long scripts should be split into segments — the model has a max token length
- Cloning quality is bounded by the reference audio — noisy or clipped recordings produce noticeably worse output
- The reference transcript needs to closely match the actual audio; even small mismatches affect speaker encoding

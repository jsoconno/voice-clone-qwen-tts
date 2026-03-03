# Examples Directory

This directory contains example files for testing the voice cloning system.

## Files

- `prompts.txt` - Example prompts for batch generation

## Usage

### Batch Generation Example

```bash
# With voice cloning
tts batch \
  --input examples/prompts.txt \
  --ref-audio your_ref.wav \
  --ref-text your_ref.txt \
  --out-dir outputs/

# Without voice cloning (basic TTS)
tts batch \
  --input examples/prompts.txt \
  --out-dir outputs/
```

## Creating Your Own Prompts

Create a text file with one prompt per line:

```text
# Comments start with #
Your first prompt here.
Your second prompt here.
Another prompt.
```

Each line will generate a separate audio file named `output_0001.wav`, `output_0002.wav`, etc.

#!/bin/bash

# Quick setup script for macOS

set -e

echo "=========================================="
echo "Voice Clone Qwen - Setup Script"
echo "=========================================="
echo ""

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | grep -oE '[0-9]+\.[0-9]+')
python_major=$(echo $python_version | cut -d. -f1)
python_minor=$(echo $python_version | cut -d. -f2)

if [ "$python_major" -lt 3 ] || ([ "$python_major" -eq 3 ] && [ "$python_minor" -lt 9 ]); then
    echo "❌ Error: Python 3.9 or later required (found $python_version)"
    exit 1
fi

echo "✓ Python $python_version detected"
echo ""

# Check if pip is available
if ! command -v pip3 &> /dev/null; then
    echo "❌ Error: pip3 not found"
    exit 1
fi

echo "Installing dependencies..."
pip3 install -e .

echo ""
echo "✓ Installation complete!"
echo ""

# Check for ffmpeg
if command -v ffmpeg &> /dev/null; then
    echo "✓ ffmpeg found: $(ffmpeg -version | head -n1)"
else
    echo "⚠️  ffmpeg not found (optional but recommended)"
    echo "   Install with: brew install ffmpeg"
fi

echo ""
echo "=========================================="
echo "Setup complete! 🎉"
echo "=========================================="
echo ""
echo "Quick start:"
echo "  1. tts speak --text 'Hello world' --out test.wav"
echo "  2. Record your voice (3-10 seconds)"
echo "  3. python scripts/make_ref.py your_voice.wav"
echo "  4. Edit your_voice.txt with exact transcript"
echo "  5. tts clone --ref-audio your_voice.wav --ref-text your_voice.txt \\"
echo "               --text 'New text' --out cloned.wav"
echo ""
echo "See README.md for detailed instructions."
echo "=========================================="

"""Test imports and basic functionality."""
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from voiceclone_qwen import QwenTTSModel, SafetyChecker
from voiceclone_qwen.audio import AudioProcessor


def main():
    print("=" * 80)
    print("VOICE CLONE QWEN - QUICK TEST")
    print("=" * 80)
    print()

    # Test imports
    print("✓ Imports successful")
    print()

    # Test device selection
    print("Testing device selection...")
    model = QwenTTSModel()
    print(f"  Device: {model.device}")
    print(f"  Dtype: {model.dtype}")
    print()

    # Test audio processor
    print("Testing audio processor...")
    processor = AudioProcessor()
    print(f"  Sample rate: {processor.sample_rate} Hz")
    print()

    # Test safety checker
    print("Testing safety checker...")
    checker = SafetyChecker()
    print("  ✓ Safety checker initialized")
    print()

    print("=" * 80)
    print("All basic tests passed!")
    print()
    print("Next steps:")
    print("  1. Install dependencies: pip install -e .")
    print("  2. Record reference audio (3-10 seconds)")
    print("  3. Validate: python scripts/make_ref.py your_voice.wav")
    print("  4. Create transcript in the .txt file")
    print("  5. Clone: tts clone --ref-audio your_voice.wav --ref-text your_voice.txt \\")
    print("                      --text 'Your text here' --out output.wav")
    print("=" * 80)


if __name__ == "__main__":
    main()

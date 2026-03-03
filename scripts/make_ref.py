#!/usr/bin/env python3
"""
Validate and prepare a reference audio clip for voice cloning.

Usage:
    python scripts/make_ref.py <audio_file> [--output-text ref.txt]
"""

import argparse
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from voiceclone_qwen.audio import AudioProcessor


def main():
    parser = argparse.ArgumentParser(
        description="Validate reference audio for voice cloning",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python scripts/make_ref.py my_voice.wav
    python scripts/make_ref.py my_voice.mp3 --output-text my_ref.txt

Tips for recording good reference audio:
  1. Duration: 3-10 seconds of clear speech
  2. Environment: Quiet room with minimal background noise
  3. Content: Natural speech, ideally a complete sentence
  4. Quality: Don't clip (stay under 70% volume), use good microphone
  5. Transcript: Must be EXACT word-for-word transcription
        """,
    )

    parser.add_argument("audio_file", type=Path, help="Audio file to validate")
    parser.add_argument(
        "--output-text",
        type=Path,
        default=None,
        help="Output text file for transcript template (default: same name as audio with .txt)",
    )
    parser.add_argument(
        "--sample-rate", type=int, default=24000, help="Target sample rate (default: 24000)"
    )

    args = parser.parse_args()

    audio_file = args.audio_file
    if not audio_file.exists():
        print(f"❌ Error: Audio file not found: {audio_file}")
        return 1

    # Determine output text file
    if args.output_text:
        output_text = args.output_text
    else:
        output_text = audio_file.with_suffix(".txt")

    print("=" * 80)
    print("REFERENCE AUDIO VALIDATION")
    print("=" * 80)
    print(f"Audio file: {audio_file}")
    print(f"Sample rate: {args.sample_rate} Hz")
    print()

    # Validate audio
    processor = AudioProcessor(sample_rate=args.sample_rate)
    is_valid, error_msg, metadata = processor.validate_reference_audio(audio_file)

    if not is_valid:
        print(f"❌ VALIDATION FAILED: {error_msg}\n")
        print("Please re-record the audio following these guidelines:")
        print("  • Duration: 3-10 seconds")
        print("  • Avoid clipping: Keep volume under 70%")
        print("  • Quiet environment: Minimize background noise")
        print("  • Clear speech: Speak naturally and clearly")
        return 1

    # Print metadata
    print("✓ VALIDATION PASSED\n")
    print("Audio metadata:")
    print(f"  Duration:       {metadata['duration']:.2f} seconds")
    print(f"  Sample rate:    {metadata['sample_rate']} Hz")
    print(f"  Max amplitude:  {metadata['max_amplitude']:.3f}")
    print(f"  SNR estimate:   {metadata['snr_db']:.1f} dB")
    print(f"  Clipped:        {metadata['is_clipped']}")
    print()

    # Quality warnings
    if metadata["snr_db"] < 15:
        print("⚠️  WARNING: Low signal-to-noise ratio detected.")
        print("   Consider re-recording in a quieter environment for best results.")
        print()

    if metadata["max_amplitude"] > 0.8:
        print("⚠️  WARNING: Audio level is quite high.")
        print("   Consider re-recording at a lower volume to avoid potential clipping.")
        print()

    # Create transcript template
    if not output_text.exists():
        template = f"""# Reference Audio Transcript
# File: {audio_file.name}
# Duration: {metadata['duration']:.2f}s

# IMPORTANT: This must be an EXACT word-for-word transcription of the audio.
# Include all words, pauses, and filler words (um, uh, etc.) if present.
# Do NOT add punctuation unless it's clearly spoken.

[WRITE YOUR EXACT TRANSCRIPT HERE]
"""
        output_text.write_text(template)
        print(f"✓ Created transcript template: {output_text}")
        print()
        print("Next steps:")
        print(f"  1. Open {output_text}")
        print("  2. Write the EXACT transcript of what was said in the audio")
        print("  3. Save the file")
        print(f"  4. Use with: tts clone --ref-audio {audio_file} --ref-text {output_text}")
    else:
        print(f"ℹ️  Transcript file already exists: {output_text}")
        print("   Delete it if you want to regenerate the template.")

    print()
    print("=" * 80)
    return 0


if __name__ == "__main__":
    sys.exit(main())

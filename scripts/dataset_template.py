#!/usr/bin/env python3
"""
Create a dataset index (JSONL) from user-owned audio files.

This script helps organize a collection of audio files and transcripts
into a structured dataset that can be used for future fine-tuning or
batch processing.

Usage:
    python scripts/dataset_template.py <audio_dir> --output dataset.jsonl
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from voiceclone_qwen.audio import AudioProcessor


def find_audio_files(directory: Path, extensions: List[str] = None) -> List[Path]:
    """Find all audio files in directory."""
    if extensions is None:
        extensions = [".wav", ".mp3", ".flac", ".ogg", ".m4a"]

    audio_files = []
    for ext in extensions:
        audio_files.extend(directory.rglob(f"*{ext}"))

    return sorted(audio_files)


def find_transcript(audio_path: Path) -> Optional[Path]:
    """Find corresponding transcript file for audio."""
    # Look for .txt file with same name
    txt_path = audio_path.with_suffix(".txt")
    if txt_path.exists():
        return txt_path

    # Look for .transcript file
    transcript_path = audio_path.parent / f"{audio_path.stem}.transcript"
    if transcript_path.exists():
        return transcript_path

    return None


def create_dataset_entry(
    audio_path: Path,
    transcript_path: Optional[Path],
    ref_audio_path: Optional[Path],
    base_dir: Path,
    validate: bool = True,
) -> Optional[dict]:
    """Create a single dataset entry."""
    # Validate audio if requested
    if validate:
        processor = AudioProcessor()
        is_valid, error_msg, metadata = processor.validate_reference_audio(audio_path)
        if not is_valid:
            print(f"  ⚠️  Skipping invalid audio: {error_msg}")
            return None

    # Read transcript
    text = None
    if transcript_path and transcript_path.exists():
        text = transcript_path.read_text().strip()
        # Remove template comments
        text = "\n".join(
            line for line in text.split("\n") if line.strip() and not line.startswith("#")
        )

    if not text:
        print(f"  ⚠️  No transcript found for {audio_path.name}")
        return None

    # Build entry with relative paths
    entry = {
        "audio": str(audio_path.relative_to(base_dir)),
        "text": text,
    }

    if ref_audio_path:
        entry["ref_audio"] = str(ref_audio_path.relative_to(base_dir))

    return entry


def main():
    parser = argparse.ArgumentParser(
        description="Create dataset index from audio files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Dataset format:
  Each line is a JSON object with:
    - audio: relative path to audio file
    - text: transcript of the audio
    - ref_audio: (optional) reference audio for voice cloning

Example:
    {"audio": "clips/sample1.wav", "text": "Hello world", "ref_audio": "ref.wav"}
    {"audio": "clips/sample2.wav", "text": "Another example"}

Directory structure:
    my_dataset/
    ├── clips/
    │   ├── sample1.wav
    │   ├── sample1.txt       # Transcript
    │   ├── sample2.wav
    │   └── sample2.txt
    └── ref.wav               # Optional shared reference

Usage:
    # Create dataset from directory
    python scripts/dataset_template.py my_dataset/clips --output dataset.jsonl

    # With shared reference audio
    python scripts/dataset_template.py my_dataset/clips \\
        --output dataset.jsonl \\
        --ref-audio my_dataset/ref.wav

SAFETY REMINDER:
  Only include audio files that:
    1. You recorded yourself, OR
    2. You have explicit permission/license to use for voice cloning

  Do NOT use this tool to scrape or process audio of real people without permission.
        """,
    )

    parser.add_argument("audio_dir", type=Path, help="Directory containing audio files")
    parser.add_argument("--output", type=Path, required=True, help="Output JSONL file")
    parser.add_argument("--ref-audio", type=Path, help="Shared reference audio for all entries")
    parser.add_argument(
        "--no-validate", action="store_true", help="Skip audio validation (faster)"
    )
    parser.add_argument(
        "--extensions",
        nargs="+",
        default=[".wav", ".mp3", ".flac"],
        help="Audio file extensions to include (default: .wav .mp3 .flac)",
    )

    args = parser.parse_args()

    audio_dir = args.audio_dir
    if not audio_dir.exists():
        print(f"❌ Error: Directory not found: {audio_dir}")
        return 1

    if not audio_dir.is_dir():
        print(f"❌ Error: Not a directory: {audio_dir}")
        return 1

    # Safety reminder
    print("=" * 80)
    print("DATASET CREATION - SAFETY REMINDER")
    print("=" * 80)
    print("Only include audio you have permission to use:")
    print("  ✓ Your own recorded voice")
    print("  ✓ Audio with explicit license/consent for voice cloning")
    print("  ✗ Audio of real people without permission")
    print("=" * 80)
    print()

    response = input("Do you confirm all audio files are properly licensed? (yes/no): ")
    if response.strip().lower() not in ["yes", "y"]:
        print("Aborting.")
        return 1

    print()
    print("=" * 80)
    print("CREATING DATASET INDEX")
    print("=" * 80)
    print(f"Audio directory: {audio_dir}")
    print(f"Output file:     {args.output}")
    print(f"Validation:      {'disabled' if args.no_validate else 'enabled'}")
    print()

    # Find audio files
    audio_files = find_audio_files(audio_dir, args.extensions)
    if not audio_files:
        print(f"❌ No audio files found in {audio_dir}")
        return 1

    print(f"Found {len(audio_files)} audio files\n")

    # Create dataset entries
    entries = []
    for audio_path in audio_files:
        print(f"Processing: {audio_path.name}")

        # Find transcript
        transcript_path = find_transcript(audio_path)

        # Create entry
        entry = create_dataset_entry(
            audio_path=audio_path,
            transcript_path=transcript_path,
            ref_audio_path=args.ref_audio,
            base_dir=audio_dir.parent,
            validate=not args.no_validate,
        )

        if entry:
            entries.append(entry)
            print(f"  ✓ Added to dataset")
        print()

    if not entries:
        print("❌ No valid entries created")
        return 1

    # Write output
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w") as f:
        for entry in entries:
            f.write(json.dumps(entry) + "\n")

    print("=" * 80)
    print(f"✓ Created dataset with {len(entries)} entries")
    print(f"✓ Saved to: {args.output}")
    print()
    print("Next steps:")
    print(f"  1. Review {args.output} to verify entries")
    print("  2. Use with batch command:")
    print(f"     tts batch --input prompts.txt --out-dir output/")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main())

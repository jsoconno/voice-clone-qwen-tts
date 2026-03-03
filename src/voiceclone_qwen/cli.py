"""Command-line interface for voice cloning and TTS."""

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

from .audio import AudioProcessor
from .model import QwenTTSModel

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES = [
    "Auto",
    "Chinese",
    "English",
    "Japanese",
    "Korean",
    "German",
    "French",
    "Russian",
    "Portuguese",
    "Spanish",
    "Italian",
]


def setup_logging(verbose: bool = False):
    """Configure logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def load_model(args) -> QwenTTSModel:
    """Instantiate QwenTTSModel from parsed args."""
    return QwenTTSModel(
        model_name=args.model,
        cache_dir=Path(args.cache_dir) if args.cache_dir else None,
        device=args.device,
    )


def _resolve_text(args) -> Optional[str]:
    """Return synthesis text from --text-file or --text."""
    if getattr(args, "text_file", None):
        p = Path(args.text_file)
        if not p.exists():
            logger.error(f"--text-file not found: {p}")
            return None
        return p.read_text().strip() or None
    return getattr(args, "text", None)


def cmd_speak(args):
    """Handle 'tts speak' command."""
    output_path = Path(args.out)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    text = _resolve_text(args)
    if not text:
        logger.error("Provide --text or --text-file.")
        return 1

    logger.info(f"Generating speech: {text[:50]}...")

    try:
        model = load_model(args)
        model.generate_speech(
            text=text,
            output_path=output_path,
            language=args.language,
            speaker_id=args.speaker_id,
        )
        print(f"✓ Generated speech saved to: {output_path}")
        return 0
    except Exception as e:
        logger.error(f"Failed to generate speech: {e}")
        return 1


def cmd_clone(args):
    """Handle 'tts clone' command."""
    ref_audio_path = Path(args.ref_audio)
    output_path = Path(args.out)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    text = _resolve_text(args)
    if not text:
        logger.error("Provide --text or --text-file.")
        return 1

    ref_text = _resolve_ref_text(args, ref_audio_path)
    if ref_text is None:
        return 1

    audio_processor = AudioProcessor()
    is_valid, error_msg, metadata = audio_processor.validate_reference_audio(ref_audio_path)
    if not is_valid:
        logger.error(f"Invalid reference audio: {error_msg}")
        return 1

    logger.info(f"Reference audio metadata: {metadata}")

    try:
        model = load_model(args)
        model.generate_speech(
            text=text,
            output_path=output_path,
            ref_audio_path=ref_audio_path,
            ref_text=ref_text,
            language=args.language,
        )
        _apply_speed(args, output_path, audio_processor)
        print(f"✓ Generated cloned speech saved to: {output_path}")
        return 0
    except Exception as e:
        logger.error(f"Failed to generate cloned speech: {e}")
        return 1


def cmd_batch(args):
    """Handle 'tts batch' command."""
    input_path = Path(args.input)
    ref_audio_path = Path(args.ref_audio) if args.ref_audio else None
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        return 1

    prompts = _read_prompts(input_path)
    if not prompts:
        logger.error("No prompts found in input file")
        return 1

    logger.info(f"Processing {len(prompts)} prompts")

    ref_text = _resolve_ref_text(args, ref_audio_path) if ref_audio_path else None

    try:
        model = load_model(args)

        if ref_audio_path and ref_text:
            logger.info("Warming up voice encoder with reference audio...")
            model.precompute_voice_prompt(ref_audio_path, ref_text)

        success_count = 0
        for idx, text in enumerate(prompts, 1):
            output_path = output_dir / f"output_{idx:04d}.wav"
            try:
                logger.info(f"[{idx}/{len(prompts)}] Generating: {text[:50]}...")
                model.generate_speech(
                    text=text,
                    output_path=output_path,
                    ref_audio_path=ref_audio_path,
                    ref_text=ref_text,
                    language=args.language,
                )
                success_count += 1
                print(f"  ✓ {output_path.name}")
            except Exception as e:
                logger.error(f"  ✗ Failed [{idx}]: {e}")

        print(f"\n✓ Generated {success_count}/{len(prompts)} audio files in {output_dir}")
        return 0 if success_count > 0 else 1

    except Exception as e:
        logger.error(f"Batch generation failed: {e}")
        return 1


def cmd_transcribe(args):
    """Handle 'tts transcribe' command — print the Whisper transcript of an audio file."""
    path = Path(args.audio)
    if not path.exists():
        logger.error(f"File not found: {path}")
        return 1

    try:
        processor = AudioProcessor()
        text = processor.transcribe(path, language=args.language if args.language != "Auto" else None)
        print(text)
        if args.out:
            Path(args.out).write_text(text)
            print(f"✓ Transcript saved to: {args.out}", file=sys.stderr)
        return 0
    except ImportError as e:
        logger.error(str(e))
        return 1
    except Exception as e:
        logger.error(f"Transcription failed: {e}")
        return 1


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _apply_speed(args, output_path: Path, audio_processor: AudioProcessor):
    """If --speed is set and != 1.0, adjust tempo in-place via ffmpeg."""
    speed = getattr(args, "speed", 1.0) or 1.0
    if speed == 1.0:
        return
    import tempfile, shutil
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    if audio_processor.adjust_speed(output_path, tmp_path, speed):
        shutil.move(str(tmp_path), str(output_path))
    else:
        tmp_path.unlink(missing_ok=True)
        logger.warning("Speed adjustment skipped (ffmpeg unavailable or failed).")


def _resolve_ref_text(args, ref_audio_path: Optional[Path]) -> Optional[str]:
    """
    Return the reference transcript from (in order of priority):
      1. --ref-text-inline
      2. --ref-text <file>
      3. Auto-transcription via Whisper (if --auto-transcribe is set)
    """
    if getattr(args, "ref_text_inline", None):
        return args.ref_text_inline.strip() or None

    if getattr(args, "ref_text", None):
        ref_text_path = Path(args.ref_text)
        if ref_text_path.exists():
            text = ref_text_path.read_text().strip()
            return text or None
        logger.warning(f"--ref-text file not found: {ref_text_path}")

    if getattr(args, "auto_transcribe", False) and ref_audio_path:
        try:
            processor = AudioProcessor()
            lang = getattr(args, "language", "Auto")
            return processor.transcribe(
                ref_audio_path,
                language=lang if lang != "Auto" else None,
            )
        except ImportError as e:
            logger.error(str(e))
            return None

    logger.error(
        "Reference text is required for voice cloning. "
        "Provide --ref-text-inline <text>, --ref-text <file>, or --auto-transcribe."
    )
    return None


def _read_prompts(path: Path) -> list[str]:
    """Read non-empty, non-comment lines from a prompts file."""
    return [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def main():
    """Main CLI entrypoint."""
    parser = argparse.ArgumentParser(
        description="Voice cloning and TTS using Qwen3-TTS",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Shared model arguments
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--model",
        default=QwenTTSModel.DEFAULT_MODEL_NAME,
        help="Model name or path (default: %(default)s)",
    )
    common.add_argument("--cache-dir", help="Model cache directory")
    common.add_argument(
        "--device", choices=["mps", "cuda", "cpu"], help="Device to use (default: auto)"
    )

    # Shared language argument (used by speak, clone, batch)
    lang_parent = argparse.ArgumentParser(add_help=False)
    lang_parent.add_argument(
        "--language",
        default="English",
        choices=SUPPORTED_LANGUAGES,
        help="Output speech language (default: English)",
    )

    # tts speak
    speak_parser = subparsers.add_parser(
        "speak", parents=[common, lang_parent], help="Generate speech from text"
    )
    speak_parser.add_argument("--text", help="Text to synthesise")
    speak_parser.add_argument("--text-file", help="Path to a file containing the text to synthesise")
    speak_parser.add_argument("--out", required=True, help="Output wav file path")
    speak_parser.add_argument(
        "--speaker-id", type=int, help="Built-in speaker ID (multi-speaker models)"
    )
    speak_parser.set_defaults(func=cmd_speak)

    # tts clone
    clone_parser = subparsers.add_parser(
        "clone", parents=[common, lang_parent], help="Generate speech with voice cloning"
    )
    clone_parser.add_argument(
        "--ref-audio", required=True, help="Reference audio file for voice cloning"
    )
    clone_parser.add_argument(
        "--ref-text", help="Path to a file containing the reference transcript"
    )
    clone_parser.add_argument(
        "--ref-text-inline", help="Reference transcript as an inline string"
    )
    clone_parser.add_argument(
        "--auto-transcribe",
        action="store_true",
        help="Auto-transcribe the reference audio via Whisper (requires openai-whisper)",
    )
    clone_parser.add_argument("--text", help="Text to synthesise")
    clone_parser.add_argument("--text-file", help="Path to a file containing the text (avoids shell quoting issues)")
    clone_parser.add_argument(
        "--speed", type=float, default=1.0,
        help="Playback speed multiplier: 0.85 = slower, 1.15 = faster (default: 1.0)",
    )
    clone_parser.add_argument("--out", required=True, help="Output wav file path")
    clone_parser.set_defaults(func=cmd_clone)

    # tts batch
    batch_parser = subparsers.add_parser(
        "batch", parents=[common, lang_parent], help="Generate speech from multiple prompts"
    )
    batch_parser.add_argument(
        "--input", required=True, help="Text file with prompts (one per line)"
    )
    batch_parser.add_argument("--ref-audio", help="Reference audio for voice cloning")
    batch_parser.add_argument(
        "--ref-text", help="Path to a file containing the reference transcript"
    )
    batch_parser.add_argument(
        "--ref-text-inline", help="Reference transcript as an inline string"
    )
    batch_parser.add_argument(
        "--auto-transcribe",
        action="store_true",
        help="Auto-transcribe the reference audio via Whisper (requires openai-whisper)",
    )
    batch_parser.add_argument("--out-dir", required=True, help="Output directory")
    batch_parser.set_defaults(func=cmd_batch)

    # tts transcribe
    transcribe_parser = subparsers.add_parser(
        "transcribe", help="Transcribe an audio file using Whisper (requires openai-whisper)"
    )
    transcribe_parser.add_argument("audio", help="Audio file to transcribe")
    transcribe_parser.add_argument(
        "--language",
        default="Auto",
        choices=SUPPORTED_LANGUAGES,
        help="Language hint for Whisper (default: Auto)",
    )
    transcribe_parser.add_argument(
        "--out", help="Save transcript to this file instead of printing to stdout"
    )
    transcribe_parser.set_defaults(func=cmd_transcribe)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    setup_logging(args.verbose)

    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        return 130
    except Exception:
        logger.exception("Unexpected error")
        return 1


if __name__ == "__main__":
    sys.exit(main())

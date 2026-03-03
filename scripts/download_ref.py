"""
Download a reference audio clip from meoconxinhxan/trump-speech-dataset-tts.

Reads the dataset's Parquet file directly via huggingface_hub + pyarrow,
bypassing the datasets audio-decoder (which requires torchcodec in v4+).

Saves audio and transcript ready for use:
    make clone REF_AUDIO=audio/trump-ref.wav TEXT="..."
    tts clone --ref-audio audio/trump-ref.wav --ref-text audio/trump-ref.txt ...
"""

import argparse
import io
import logging
from pathlib import Path

import numpy as np
import soundfile as sf

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

DATASET_ID = "meoconxinhxan/trump-speech-dataset-tts"
PARQUET_FILE = "data/train-00000-of-00001.parquet"
DEFAULT_OUT_AUDIO = "audio/trump-ref.wav"
DEFAULT_OUT_TEXT = "audio/trump-ref.txt"
TARGET_SR = 24_000


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def download_parquet() -> Path:
    """Download the dataset Parquet file via huggingface_hub and return its path."""
    try:
        from huggingface_hub import hf_hub_download  # type: ignore[import]
    except ImportError as exc:
        raise ImportError(
            "huggingface_hub is required. Install it with:\n"
            "    pip install huggingface_hub"
        ) from exc

    logger.info(f"Downloading {PARQUET_FILE} from {DATASET_ID} ...")
    path = hf_hub_download(
        repo_id=DATASET_ID,
        filename=PARQUET_FILE,
        repo_type="dataset",
    )
    logger.info(f"Parquet cached at: {path}")
    return Path(path)


def read_parquet(parquet_path: Path):
    """Read the Parquet file and return a pyarrow Table."""
    try:
        import pyarrow.parquet as pq  # type: ignore[import]
    except ImportError as exc:
        raise ImportError("pyarrow is required: pip install pyarrow") from exc

    return pq.read_table(parquet_path)


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------

def decode_row(row: dict) -> tuple[np.ndarray, int]:
    """Decode raw audio bytes from a Parquet row into (samples, sample_rate)."""
    # The column is named 'path' in this dataset (HuggingFace Audio struct)
    audio = row.get("path") or row.get("audio") or {}

    raw_bytes = audio.get("bytes") if isinstance(audio, dict) else None
    if not raw_bytes:
        raise ValueError("No audio bytes found in row.")

    samples, sr = sf.read(io.BytesIO(raw_bytes), dtype="float32", always_2d=False)
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    return samples, sr


def resample(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    if orig_sr == target_sr:
        return audio
    import librosa  # type: ignore[import]
    return librosa.resample(audio, orig_sr=orig_sr, target_sr=target_sr)


def row_as_dict(table, idx: int) -> dict:
    """Return a single row from a pyarrow Table as a plain Python dict."""
    return {col: table.column(col)[idx].as_py() for col in table.schema.names}


# ---------------------------------------------------------------------------
# Clip selection
# ---------------------------------------------------------------------------

def pick_single_clip(table, min_dur: float, max_dur: float):
    """Return the first row whose decoded duration is in [min_dur, max_dur]."""
    for i in range(len(table)):
        row = row_as_dict(table, i)
        try:
            samples, sr = decode_row(row)
        except Exception:
            continue
        duration = len(samples) / sr
        if min_dur <= duration <= max_dur:
            return samples, sr, row.get("transcript", ""), duration
    return None


def concatenate_clips(table, target_dur: float, max_dur: float):
    """Concatenate short clips until target_dur seconds is reached."""
    parts: list[np.ndarray] = []
    transcripts: list[str] = []
    total = 0.0
    sr = TARGET_SR

    for i in range(len(table)):
        if total >= target_dur:
            break
        row = row_as_dict(table, i)
        if not (row.get("transcript") or "").strip():
            continue
        try:
            samples, sr = decode_row(row)
        except Exception:
            continue
        duration = len(samples) / sr
        if total + duration > max_dur:
            continue
        parts.append(samples)
        transcripts.append(row["transcript"].strip())
        total += duration

    if not parts:
        return None

    silence = np.zeros(int(sr * 0.3), dtype=np.float32)
    audio = np.concatenate([s for pair in zip(parts, [silence] * len(parts)) for s in pair])
    return audio, sr, " ".join(transcripts), total


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def save(audio: np.ndarray, sr: int, transcript: str, audio_path: Path, text_path: Path):
    resampled = resample(audio, sr, TARGET_SR)
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(audio_path), resampled, TARGET_SR)
    text_path.write_text(transcript)
    logger.info(f"Saved audio      → {audio_path}  ({len(resampled)/TARGET_SR:.1f}s)")
    logger.info(f"Saved transcript → {text_path}")
    logger.info(f"Transcript: {transcript[:120]}{'...' if len(transcript) > 120 else ''}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out-audio", default=DEFAULT_OUT_AUDIO)
    parser.add_argument("--out-text", default=DEFAULT_OUT_TEXT)
    parser.add_argument("--min-dur", type=float, default=10.0)
    parser.add_argument("--max-dur", type=float, default=20.0)
    parser.add_argument("--row", type=int, default=None, help="Use a specific row index")
    args = parser.parse_args()

    audio_path = Path(args.out_audio)
    text_path = Path(args.out_text)

    parquet_path = download_parquet()
    table = read_parquet(parquet_path)
    logger.info(f"Dataset loaded: {len(table)} rows")

    if args.row is not None:
        row = row_as_dict(table, args.row)
        samples, sr = decode_row(row)
        duration = len(samples) / sr
        logger.info(f"Row {args.row}: {duration:.1f}s — {row.get('transcript', '')[:80]}")
        save(samples, sr, row.get("transcript", ""), audio_path, text_path)
    else:
        logger.info(f"Searching for a clip between {args.min_dur}s and {args.max_dur}s ...")
        result = pick_single_clip(table, args.min_dur, args.max_dur)

        if result:
            samples, sr, transcript, duration = result
            logger.info(f"Found single clip: {duration:.1f}s")
        else:
            logger.info(f"No single clip found — concatenating clips to reach {args.min_dur}s ...")
            result = concatenate_clips(table, target_dur=args.min_dur, max_dur=args.max_dur)
            if result is None:
                logger.error("Could not build a clip. Try adjusting --min-dur / --max-dur.")
                raise SystemExit(1)
            samples, sr, transcript, duration = result
            logger.info(f"Concatenated clip: {duration:.1f}s")

        save(samples, sr, transcript, audio_path, text_path)

    print(f"\n✓ Reference audio ready: {audio_path}")
    print(f"✓ Transcript ready:      {text_path}")
    print(f"\nNext step:")
    print(f'  make clone REF_AUDIO={audio_path} TEXT="Your text here" OUT=output/cloned.wav')


if __name__ == "__main__":
    main()

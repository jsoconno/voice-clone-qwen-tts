"""Audio utilities for validation, processing, and wav generation."""

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Tuple

import librosa
import numpy as np
import soundfile as sf

logger = logging.getLogger(__name__)


class AudioProcessor:
    """Handles audio file operations and validation."""

    DEFAULT_SAMPLE_RATE = 24000
    MIN_DURATION = 0.5   # seconds
    MAX_DURATION = 30.0  # seconds
    MIN_SNR = 10.0       # dB

    def __init__(self, sample_rate: int = DEFAULT_SAMPLE_RATE):
        self.sample_rate = sample_rate

    def load_audio(self, path: Path, target_sr: Optional[int] = None) -> np.ndarray:
        """Load an audio file, resampling to target_sr if needed."""
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")
        sr = target_sr or self.sample_rate
        audio, _ = librosa.load(str(path), sr=sr, mono=True)
        return audio

    def save_audio(self, audio: np.ndarray, path: Path, sample_rate: Optional[int] = None):
        """Save a waveform to a wav file, creating parent directories as needed."""
        path.parent.mkdir(parents=True, exist_ok=True)
        sr = sample_rate or self.sample_rate
        sf.write(str(path), audio, sr)
        logger.info(f"Saved audio to {path}")

    def validate_reference_audio(
        self, path: Path
    ) -> Tuple[bool, Optional[str], Optional[dict]]:
        """
        Validate a reference audio file for voice cloning.

        Returns:
            (is_valid, error_message, metadata_dict)
            error_message and metadata_dict are None when not applicable.
        """
        if not path.exists():
            return False, f"File not found: {path}", None

        try:
            audio = self.load_audio(path)
        except Exception as e:
            return False, f"Failed to load audio: {e}", None

        duration = len(audio) / self.sample_rate

        if duration < self.MIN_DURATION:
            return (
                False,
                f"Audio too short: {duration:.2f}s (minimum {self.MIN_DURATION}s)",
                None,
            )
        if duration > self.MAX_DURATION:
            return (
                False,
                f"Audio too long: {duration:.2f}s (maximum {self.MAX_DURATION}s)",
                None,
            )

        max_amplitude = np.abs(audio).max()
        if max_amplitude >= 0.99:
            return (
                False,
                f"Audio is clipped (max amplitude: {max_amplitude:.3f}). Re-record at a lower volume.",
                None,
            )

        snr = self._estimate_snr(audio)
        if snr < self.MIN_SNR:
            logger.warning(f"Low SNR detected: {snr:.1f} dB (recommended minimum: {self.MIN_SNR} dB)")

        metadata = {
            "duration": duration,
            "sample_rate": self.sample_rate,
            "max_amplitude": max_amplitude,
            "snr_db": snr,
        }
        return True, None, metadata

    def _estimate_snr(self, audio: np.ndarray) -> float:
        """
        Estimate SNR using a simple energy-percentile heuristic.

        Signal energy = mean energy of the top 50 % of frames.
        Noise energy  = mean energy of the bottom 10 % of frames.
        """
        frame_length = int(0.025 * self.sample_rate)
        hop_length = frame_length // 2

        frames = librosa.util.frame(audio, frame_length=frame_length, hop_length=hop_length)
        energies = np.sum(frames ** 2, axis=0)

        signal_energy = np.mean(energies[energies >= np.percentile(energies, 50)])
        noise_energy = np.mean(energies[energies <= np.percentile(energies, 10)])

        if noise_energy == 0:
            return float("inf")

        return 10 * np.log10(signal_energy / noise_energy)

    def trim_silence(
        self, audio: np.ndarray, top_db: float = 30.0, margin: float = 0.1
    ) -> np.ndarray:
        """
        Trim silence from beginning and end of audio, then re-pad with a
        short margin so speech isn't cut too tightly.

        Args:
            audio: Audio waveform
            top_db: Silence threshold in dB below peak
            margin: Seconds of silence to restore around the speech region

        Returns:
            Trimmed (and margin-padded) audio, or original if result is too short
        """
        trimmed, _ = librosa.effects.trim(audio, top_db=top_db)

        margin_samples = int(margin * self.sample_rate)
        if len(trimmed) <= margin_samples * 2:
            return audio

        silence = np.zeros(margin_samples, dtype=audio.dtype)
        return np.concatenate([silence, trimmed, silence])

    def transcribe(self, path: Path, language: Optional[str] = None) -> str:
        """
        Transcribe an audio file to text using OpenAI Whisper.

        This is used to automatically generate the ref_text required by
        Qwen3-TTS voice cloning when the user doesn't supply one manually.

        Args:
            path:     Path to the audio file.
            language: ISO-639-1 language code hint (e.g. "en"). Pass None
                      for automatic detection.

        Returns:
            The transcribed text string.

        Raises:
            ImportError: if openai-whisper is not installed.
            FileNotFoundError: if the audio file does not exist.
        """
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")

        try:
            import whisper  # type: ignore[import]
        except ImportError as exc:
            raise ImportError(
                "openai-whisper is required for auto-transcription. Install it with:\n"
                "    pip install openai-whisper"
            ) from exc

        logger.info(f"Transcribing {path} ...")
        model = whisper.load_model("base")
        result = model.transcribe(str(path), language=language, fp16=False)
        text = result["text"].strip()
        logger.info(f"Transcript: {text[:80]}{'...' if len(text) > 80 else ''}")
        return text

    def adjust_speed(self, input_path: Path, output_path: Path, speed: float) -> bool:
        """
        Change playback speed without altering pitch using ffmpeg's atempo filter.

        Args:
            input_path:  Source wav file.
            output_path: Destination wav file.
            speed:       Playback multiplier. 0.85 = 15% slower, 1.15 = 15% faster.
                         Valid range: 0.5 – 2.0.

        Returns:
            True on success, False if ffmpeg is unavailable or the command fails.
        """
        if not shutil.which("ffmpeg"):
            logger.warning("ffmpeg not found — cannot adjust speed.")
            return False

        speed = max(0.5, min(2.0, speed))

        # atempo is limited to [0.5, 2.0] per filter instance; chain two for
        # values outside that range (e.g. 0.25 = atempo=0.5,atempo=0.5).
        if speed < 0.5:
            filter_str = f"atempo={speed**0.5:.4f},atempo={speed**0.5:.4f}"
        elif speed > 2.0:
            filter_str = f"atempo={speed**0.5:.4f},atempo={speed**0.5:.4f}"
        else:
            filter_str = f"atempo={speed:.4f}"

        try:
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", str(input_path),
                    "-filter:a", filter_str,
                    str(output_path),
                ],
                check=True,
                capture_output=True,
            )
            logger.info(f"Speed adjusted ({speed}x) → {output_path}")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"ffmpeg speed adjustment failed: {e.stderr.decode()}")
            return False

    def adjust_pitch(self, input_path: Path, output_path: Path, semitones: float) -> bool:
        """
        Shift pitch by a number of semitones without changing playback speed.

        Uses ffmpeg's asetrate (reinterprets sample rate, shifting pitch) followed
        by aresample (restores original sample rate). Positive semitones = higher
        pitch, negative = lower.

        Args:
            input_path:  Source wav file.
            output_path: Destination wav file.
            semitones:   Semitones to shift. ±1 = one half-step, ±12 = one octave.

        Returns:
            True on success, False if ffmpeg is unavailable or the command fails.
        """
        if semitones == 0.0:
            return True

        if not shutil.which("ffmpeg"):
            logger.warning("ffmpeg not found — cannot adjust pitch.")
            return False

        try:
            info = sf.info(str(input_path))
            sr = info.samplerate
        except Exception:
            sr = self.sample_rate

        factor = 2 ** (semitones / 12)
        shifted_sr = int(sr * factor)
        filter_str = f"asetrate={shifted_sr},aresample={sr}"

        try:
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", str(input_path),
                    "-filter:a", filter_str,
                    str(output_path),
                ],
                check=True,
                capture_output=True,
            )
            logger.info(f"Pitch adjusted ({semitones:+.2f} semitones) → {output_path}")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"ffmpeg pitch adjustment failed: {e.stderr.decode()}")
            return False

    def resample_with_ffmpeg(
        self, input_path: Path, output_path: Path, target_sr: int
    ) -> bool:
        """
        Resample audio using ffmpeg, falling back gracefully if unavailable.

        Returns True on success, False if ffmpeg is not found or the command fails.
        """
        if not shutil.which("ffmpeg"):
            logger.warning("ffmpeg not found, falling back to librosa")
            return False

        try:
            subprocess.run(
                [
                    "ffmpeg", "-i", str(input_path),
                    "-ar", str(target_sr),
                    "-ac", "1",
                    "-y", str(output_path),
                ],
                check=True,
                capture_output=True,
            )
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"ffmpeg failed: {e.stderr.decode()}")
            return False

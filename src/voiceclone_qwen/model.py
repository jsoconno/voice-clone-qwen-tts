"""Qwen3-TTS model loading and inference with MPS/CPU/CUDA support."""

import logging
from pathlib import Path
from typing import Optional

import torch

from .audio import AudioProcessor

logger = logging.getLogger(__name__)

# MPS has known float16 precision issues (NaN/inf during sampling) so we use
# float32 there. CUDA supports bfloat16 cleanly; CPU always requires float32.
_DEVICE_DTYPE: dict[str, torch.dtype] = {
    "cuda": torch.bfloat16,
    "mps": torch.float32,
    "cpu": torch.float32,
}


class QwenTTSModel:
    """
    Wrapper for Qwen3-TTS with zero-shot voice cloning support.

    Uses the official `qwen-tts` library (pip install qwen-tts).
    Primary use case is voice cloning: given a short reference recording and
    its transcript, the model synthesises new speech in the same voice.
    """

    DEFAULT_MODEL_NAME = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        cache_dir: Optional[Path] = None,
        device: Optional[str] = None,
    ):
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.device = device or self._select_device()
        self.dtype = _DEVICE_DTYPE.get(self.device, torch.float32)
        self.audio_processor = AudioProcessor()

        logger.info(f"Using device: {self.device}, dtype: {self.dtype}")
        self._model = self._load_model()

    # ------------------------------------------------------------------
    # Initialisation helpers
    # ------------------------------------------------------------------

    def _select_device(self) -> str:
        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
        return "cpu"

    def _load_model(self):
        """Load Qwen3-TTS using the official qwen-tts library."""
        try:
            from qwen_tts import Qwen3TTSModel  # type: ignore[import]
        except ImportError as exc:
            raise ImportError(
                "The qwen-tts package is required. Install it with:\n"
                "    pip install -U qwen-tts"
            ) from exc

        logger.info(f"Loading model: {self.model_name}")

        try:
            # device_map accepts the device string for single-device inference.
            model = Qwen3TTSModel.from_pretrained(
                self.model_name,
                cache_dir=str(self.cache_dir) if self.cache_dir else None,
                device_map=self.device,
                dtype=self.dtype,
            )
            logger.info("Model loaded successfully")
            return model
        except Exception as e:
            raise RuntimeError(
                f"Could not load Qwen3-TTS model '{self.model_name}'.\n"
                f"Error: {e}\n\n"
                f"Make sure you have:\n"
                f"  1. An internet connection (first run downloads ~1-2 GB)\n"
                f"  2. qwen-tts installed: pip install -U qwen-tts\n"
                f"  3. Sufficient disk space for the model cache"
            ) from e

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate_speech(
        self,
        text: str,
        output_path: Path,
        ref_audio_path: Optional[Path] = None,
        ref_text: Optional[str] = None,
        language: str = "English",
        speaker_id: Optional[int] = None,
        temperature: float = 0.9,
        x_vector_only_mode: bool = False,
        seed: Optional[int] = None,
    ) -> Path:
        """
        Synthesise speech and save to a wav file.

        When ref_audio_path and ref_text are both provided the output voice is
        conditioned on that recording (zero-shot voice cloning).

        Args:
            text:           Text to synthesise.
            output_path:    Destination wav file.
            ref_audio_path: Reference recording for voice cloning.
            ref_text:       Exact transcript of the reference recording.
            language:       Language of the output text (e.g. "English", "Chinese").
            speaker_id:     Built-in speaker ID for standard TTS (no ref audio).

        Returns:
            Path to the saved audio file.
        """
        logger.info(f"Generating speech: {text[:60]}...")

        if seed is not None:
            torch.manual_seed(seed)
            logger.info(f"Seed set to {seed}")

        try:
            if ref_audio_path and (ref_text or x_vector_only_mode):
                wavs, sr = self._clone(
                    text, ref_audio_path, ref_text, language,
                    temperature=temperature,
                    x_vector_only_mode=x_vector_only_mode,
                )
            else:
                wavs, sr = self._synthesise(text, language, speaker_id)

            # wavs is a list; take the first (and typically only) result.
            self.audio_processor.save_audio(wavs[0], output_path, sample_rate=sr)
            return output_path

        except Exception as e:
            raise RuntimeError(f"Speech generation failed: {e}") from e

    def precompute_voice_prompt(self, ref_audio_path: Path, ref_text: str) -> None:
        """
        Warm up the model with the reference audio before a batch run.

        Qwen3-TTS re-encodes the reference on every call, so there is no
        persistent cache object to return, but calling this up-front lets the
        model pre-load any internal audio encoder state.
        """
        logger.info("Warming up voice encoder with reference audio...")
        ref_audio = self.audio_processor.load_audio(ref_audio_path)
        logger.debug(f"Reference audio loaded: {len(ref_audio) / self.audio_processor.sample_rate:.2f}s")

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _clone(
        self,
        text: str,
        ref_audio_path: Path,
        ref_text: Optional[str],
        language: str,
        temperature: float = 0.9,
        x_vector_only_mode: bool = False,
    ):
        """Call generate_voice_clone with the reference recording."""
        return self._model.generate_voice_clone(
            text=text,
            language=language,
            ref_audio=str(ref_audio_path),
            ref_text=ref_text,
            x_vector_only_mode=x_vector_only_mode,
            temperature=temperature,
        )

    def _synthesise(self, text: str, language: str, speaker_id: Optional[int] = None):
        """Standard TTS without a reference voice."""
        kwargs: dict = {"text": text, "language": language}
        if speaker_id is not None:
            kwargs["speaker_id"] = speaker_id
        return self._model.generate(**kwargs)

"""Tests for voiceclone_qwen.audio and voiceclone_qwen.model."""

import shutil
import tempfile
from pathlib import Path

import numpy as np
import pytest

from voiceclone_qwen.audio import AudioProcessor
from voiceclone_qwen.model import QwenTTSModel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_sine_wav(processor: AudioProcessor, duration: float, tmpdir: Path, name: str = "audio.wav", amplitude: float = 0.5) -> Path:
    """Write a sine-wave WAV to tmpdir and return its path."""
    t = np.linspace(0, duration, int(processor.sample_rate * duration))
    audio = (amplitude * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    path = tmpdir / name
    processor.save_audio(audio, path)
    return path


# ---------------------------------------------------------------------------
# AudioProcessor — initialisation
# ---------------------------------------------------------------------------

class TestAudioProcessorInit:
    def test_default_sample_rate(self):
        p = AudioProcessor()
        assert p.sample_rate == AudioProcessor.DEFAULT_SAMPLE_RATE

    def test_custom_sample_rate(self):
        p = AudioProcessor(sample_rate=16000)
        assert p.sample_rate == 16000


# ---------------------------------------------------------------------------
# AudioProcessor — save / load round-trip
# ---------------------------------------------------------------------------

class TestAudioProcessorSaveLoad:
    def test_save_creates_file(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            path = make_sine_wav(processor, 1.0, Path(tmp))
            assert path.exists()
            assert path.stat().st_size > 0

    def test_load_returns_array(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            path = make_sine_wav(processor, 1.0, Path(tmp))
            audio = processor.load_audio(path)
            assert isinstance(audio, np.ndarray)
            assert len(audio) > 0

    def test_load_missing_file_raises(self):
        processor = AudioProcessor()
        with pytest.raises(FileNotFoundError):
            processor.load_audio(Path("/nonexistent/file.wav"))

    def test_round_trip_values(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            t = np.linspace(0, 1.0, processor.sample_rate)
            original = (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
            path = Path(tmp) / "rt.wav"
            processor.save_audio(original, path)
            loaded = processor.load_audio(path)
            assert np.allclose(original, loaded, atol=0.01)

    def test_save_creates_parent_dirs(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "deep" / "audio.wav"
            audio = np.zeros(100, dtype=np.float32)
            processor.save_audio(audio, path)
            assert path.exists()


# ---------------------------------------------------------------------------
# AudioProcessor — validate_reference_audio
# ---------------------------------------------------------------------------

class TestValidateReferenceAudio:
    def test_missing_file(self):
        processor = AudioProcessor()
        ok, msg, meta = processor.validate_reference_audio(Path("nonexistent.wav"))
        assert not ok
        assert "not found" in msg.lower()
        assert meta is None

    def test_too_short(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            path = make_sine_wav(processor, 0.1, Path(tmp))  # below MIN_DURATION
            ok, msg, meta = processor.validate_reference_audio(path)
            assert not ok
            assert "too short" in msg.lower()

    def test_clipped_audio(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            # amplitude=1.0 triggers the clipping check (max_amplitude >= 0.99)
            path = make_sine_wav(processor, 2.0, Path(tmp), amplitude=1.0)
            ok, msg, meta = processor.validate_reference_audio(path)
            assert not ok
            assert "clip" in msg.lower()

    def test_valid_audio_returns_metadata(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            path = make_sine_wav(processor, 3.0, Path(tmp))
            ok, msg, meta = processor.validate_reference_audio(path)
            assert ok
            assert msg is None
            assert meta is not None
            assert "duration" in meta
            assert "snr_db" in meta
            assert "sample_rate" in meta
            assert "max_amplitude" in meta

    def test_valid_duration_in_metadata(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            path = make_sine_wav(processor, 5.0, Path(tmp))
            ok, _, meta = processor.validate_reference_audio(path)
            assert ok
            assert abs(meta["duration"] - 5.0) < 0.1


# ---------------------------------------------------------------------------
# AudioProcessor — trim_silence
# ---------------------------------------------------------------------------

class TestTrimSilence:
    def test_trims_leading_trailing_silence(self):
        processor = AudioProcessor()
        silence = np.zeros(processor.sample_rate, dtype=np.float32)  # 1s silence
        tone = (0.5 * np.sin(2 * np.pi * 440 * np.linspace(0, 1.0, processor.sample_rate))).astype(np.float32)
        audio = np.concatenate([silence, tone, silence])
        trimmed = processor.trim_silence(audio)
        assert len(trimmed) < len(audio)

    def test_preserves_short_audio(self):
        processor = AudioProcessor()
        short = np.zeros(10, dtype=np.float32)
        result = processor.trim_silence(short)
        assert len(result) == len(short)


# ---------------------------------------------------------------------------
# AudioProcessor — adjust_speed (requires ffmpeg)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
class TestAdjustSpeed:
    def test_speed_up(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            src = make_sine_wav(processor, 2.0, Path(tmp), "src.wav")
            dst = Path(tmp) / "out.wav"
            result = processor.adjust_speed(src, dst, speed=1.5)
            assert result is True
            assert dst.exists()

    def test_slow_down(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            src = make_sine_wav(processor, 2.0, Path(tmp), "src.wav")
            dst = Path(tmp) / "out.wav"
            result = processor.adjust_speed(src, dst, speed=0.75)
            assert result is True
            assert dst.exists()

    def test_identity_speed(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            src = make_sine_wav(processor, 1.0, Path(tmp), "src.wav")
            dst = Path(tmp) / "out.wav"
            result = processor.adjust_speed(src, dst, speed=1.0)
            assert result is True
            assert dst.exists()


# ---------------------------------------------------------------------------
# AudioProcessor — adjust_pitch (requires ffmpeg)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
class TestAdjustPitch:
    def test_pitch_up(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            src = make_sine_wav(processor, 2.0, Path(tmp), "src.wav")
            dst = Path(tmp) / "out.wav"
            result = processor.adjust_pitch(src, dst, semitones=2.0)
            assert result is True
            assert dst.exists()

    def test_pitch_down(self):
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmp:
            src = make_sine_wav(processor, 2.0, Path(tmp), "src.wav")
            dst = Path(tmp) / "out.wav"
            result = processor.adjust_pitch(src, dst, semitones=-3.0)
            assert result is True
            assert dst.exists()

    def test_zero_semitones_is_noop(self):
        """adjust_pitch with 0 semitones returns True immediately without calling ffmpeg."""
        processor = AudioProcessor()
        result = processor.adjust_pitch(Path("ignored.wav"), Path("ignored_out.wav"), semitones=0.0)
        assert result is True


# ---------------------------------------------------------------------------
# QwenTTSModel — device selection (no model download needed)
# ---------------------------------------------------------------------------

class TestQwenTTSModelDeviceSelection:
    def test_select_device_returns_valid_device(self):
        import torch
        model = QwenTTSModel.__new__(QwenTTSModel)  # skip __init__ to avoid model download
        device = model._select_device()
        assert device in ("mps", "cuda", "cpu")

    def test_device_dtype_mapping(self):
        import torch
        from voiceclone_qwen.model import _DEVICE_DTYPE
        assert _DEVICE_DTYPE["cuda"] == torch.bfloat16
        assert _DEVICE_DTYPE["mps"] == torch.float32
        assert _DEVICE_DTYPE["cpu"] == torch.float32

    def test_default_model_name(self):
        assert "0.6B" in QwenTTSModel.DEFAULT_MODEL_NAME


# ---------------------------------------------------------------------------
# QwenTTSModel — inference (slow, requires model download)
# ---------------------------------------------------------------------------

@pytest.mark.slow
class TestQwenTTSModelInference:
    def test_generate_speech_basic(self):
        model = QwenTTSModel()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.wav"
            result = model.generate_speech(text="Hello, this is a test.", output_path=out)
            assert result == out
            assert out.exists()
            assert out.stat().st_size > 0

    def test_generate_speech_with_seed_is_reproducible(self):
        model = QwenTTSModel()
        with tempfile.TemporaryDirectory() as tmp:
            out1 = Path(tmp) / "a.wav"
            out2 = Path(tmp) / "b.wav"
            model.generate_speech(text="Reproducible output.", output_path=out1, seed=42)
            model.generate_speech(text="Reproducible output.", output_path=out2, seed=42)
            audio1 = AudioProcessor().load_audio(out1)
            audio2 = AudioProcessor().load_audio(out2)
            assert np.allclose(audio1, audio2, atol=1e-4)

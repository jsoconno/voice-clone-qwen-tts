"""Basic smoke tests for voice cloning functionality."""

import tempfile
from pathlib import Path

import numpy as np
import pytest

from voiceclone_qwen.audio import AudioProcessor
from voiceclone_qwen.model import QwenTTSModel
from voiceclone_qwen.safety import SafetyChecker, SafetyViolation


class TestAudioProcessor:
    """Tests for audio processing utilities."""

    def test_audio_processor_init(self):
        """Test audio processor initialization."""
        processor = AudioProcessor(sample_rate=24000)
        assert processor.sample_rate == 24000

    def test_save_and_load_audio(self):
        """Test saving and loading audio files."""
        processor = AudioProcessor()

        # Generate test audio
        duration = 1.0
        sample_rate = processor.sample_rate
        t = np.linspace(0, duration, int(sample_rate * duration))
        audio = 0.5 * np.sin(2 * np.pi * 440 * t)

        # Save and load
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test.wav"
            processor.save_audio(audio.astype(np.float32), path)

            assert path.exists()

            loaded = processor.load_audio(path)
            assert len(loaded) > 0
            assert np.allclose(audio, loaded, atol=0.01)

    def test_validate_reference_audio_missing_file(self):
        """Test validation of missing audio file."""
        processor = AudioProcessor()
        is_valid, error_msg, _ = processor.validate_reference_audio(Path("nonexistent.wav"))

        assert not is_valid
        assert "not found" in error_msg.lower()

    def test_validate_reference_audio_too_short(self):
        """Test validation rejects audio that's too short."""
        processor = AudioProcessor()

        # Create very short audio
        short_audio = np.random.randn(int(0.2 * processor.sample_rate)).astype(np.float32)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "short.wav"
            processor.save_audio(short_audio, path)

            is_valid, error_msg, _ = processor.validate_reference_audio(path)

            assert not is_valid
            assert "too short" in error_msg.lower()

    def test_validate_reference_audio_clipped(self):
        """Test validation detects clipped audio."""
        processor = AudioProcessor()

        # Create clipped audio
        duration = 2.0
        clipped_audio = np.ones(int(duration * processor.sample_rate)).astype(np.float32)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "clipped.wav"
            processor.save_audio(clipped_audio, path)

            is_valid, error_msg, _ = processor.validate_reference_audio(path)

            assert not is_valid
            assert "clip" in error_msg.lower()

    def test_validate_reference_audio_valid(self):
        """Test validation passes for good audio."""
        processor = AudioProcessor()

        # Create valid audio
        duration = 3.0
        t = np.linspace(0, duration, int(processor.sample_rate * duration))
        audio = 0.5 * np.sin(2 * np.pi * 440 * t).astype(np.float32)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "valid.wav"
            processor.save_audio(audio, path)

            is_valid, error_msg, metadata = processor.validate_reference_audio(path)

            assert is_valid
            assert error_msg is None
            assert metadata is not None
            assert "duration" in metadata
            assert "snr_db" in metadata


class TestSafetyChecker:
    """Tests for safety guardrails."""

    def test_safety_checker_init(self):
        """Test safety checker initialization."""
        checker = SafetyChecker()
        assert checker is not None

    def test_check_clone_request_missing_file(self):
        """Test safety check rejects missing audio file."""
        checker = SafetyChecker()

        is_allowed, reason = checker.check_clone_request(
            text="Test text",
            ref_audio_path=Path("nonexistent.wav"),
            ref_text="Test",
        )

        assert not is_allowed
        assert "not found" in reason.lower()

    def test_check_clone_request_prohibited_patterns(self):
        """Test safety check rejects prohibited terms."""
        checker = SafetyChecker()

        # Create dummy audio file
        with tempfile.TemporaryDirectory() as tmpdir:
            audio_path = Path(tmpdir) / "test.wav"
            audio_path.write_bytes(b"dummy")

            # Test various prohibited patterns
            prohibited_texts = [
                "clone trump voice",
                "Obama speech",
                "celebrity impression",
                "famous person voice",
            ]

            for text in prohibited_texts:
                is_allowed, reason = checker.check_clone_request(
                    text=text,
                    ref_audio_path=audio_path,
                    ref_text="sample",
                )

                assert not is_allowed, f"Should reject: {text}"
                assert "public figure" in reason.lower() or "real person" in reason.lower()

    def test_check_clone_request_allowed(self):
        """Test safety check allows safe requests."""
        checker = SafetyChecker()

        # Create valid audio file
        processor = AudioProcessor()
        with tempfile.TemporaryDirectory() as tmpdir:
            audio_path = Path(tmpdir) / "my_voice.wav"

            # Create valid audio
            duration = 3.0
            t = np.linspace(0, duration, int(processor.sample_rate * duration))
            audio = 0.5 * np.sin(2 * np.pi * 440 * t).astype(np.float32)
            processor.save_audio(audio, audio_path)

            is_allowed, reason = checker.check_clone_request(
                text="This is my own voice sample",
                ref_audio_path=audio_path,
                ref_text="My reference text",
                license_proof="Self-recorded",
            )

            assert is_allowed
            assert reason is None


class TestQwenTTSModel:
    """Tests for model loading and inference."""

    @pytest.mark.slow
    def test_model_device_selection(self):
        """Test automatic device selection."""
        model = QwenTTSModel()
        assert model.device in ["mps", "cuda", "cpu"]

    @pytest.mark.slow
    def test_model_loading(self):
        """Test model loads without errors."""
        model = QwenTTSModel()
        assert model.model is not None
        assert model.tokenizer is not None

    @pytest.mark.slow
    def test_generate_speech_basic(self):
        """Test basic speech generation."""
        model = QwenTTSModel()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.wav"

            result = model.generate_speech(
                text="Hello, this is a test.",
                output_path=output_path,
            )

            assert result == output_path
            assert output_path.exists()
            assert output_path.stat().st_size > 0

    @pytest.mark.slow
    def test_generate_speech_with_clone(self):
        """Test speech generation with voice cloning."""
        model = QwenTTSModel()
        processor = AudioProcessor()

        with tempfile.TemporaryDirectory() as tmpdir:
            # Create reference audio
            ref_path = Path(tmpdir) / "ref.wav"
            duration = 3.0
            t = np.linspace(0, duration, int(processor.sample_rate * duration))
            ref_audio = 0.5 * np.sin(2 * np.pi * 440 * t).astype(np.float32)
            processor.save_audio(ref_audio, ref_path)

            # Generate cloned speech
            output_path = Path(tmpdir) / "output.wav"

            result = model.generate_speech(
                text="This is a cloned voice test.",
                output_path=output_path,
                ref_audio_path=ref_path,
                ref_text="Reference text here",
            )

            assert result == output_path
            assert output_path.exists()
            assert output_path.stat().st_size > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

"""FastAPI server exposing the Qwen3-TTS voice cloning pipeline as a REST API."""

import logging
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from voiceclone_qwen.audio import AudioProcessor  # noqa: E402
from voiceclone_qwen.model import QwenTTSModel  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Voice Clone API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

VALID_MODELS = {
    "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
    "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
}

# Models are loaded lazily and cached by name.
_model_cache: dict[str, QwenTTSModel] = {}


def get_model(model_name: str = QwenTTSModel.DEFAULT_MODEL_NAME) -> QwenTTSModel:
    if model_name not in VALID_MODELS:
        raise ValueError(f"Unknown model: {model_name}. Valid options: {sorted(VALID_MODELS)}")
    if model_name not in _model_cache:
        logger.info(f"Loading model {model_name} (first request for this size)…")
        _model_cache[model_name] = QwenTTSModel(model_name=model_name)
        logger.info(f"Model ready: {model_name}")
    return _model_cache[model_name]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health():
    return {"status": "ok", "loaded_models": list(_model_cache.keys())}


@app.get("/api/models")
def list_models():
    return {"models": sorted(VALID_MODELS), "loaded": list(_model_cache.keys())}


@app.post("/api/transcribe")
async def transcribe(
    audio: UploadFile = File(...),
    language: str = Form("Auto"),
):
    """
    Transcribe an uploaded audio file using Whisper.

    Returns {"transcript": "<text>"}.
    """
    suffix = Path(audio.filename or "audio.wav").suffix or ".wav"

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        shutil.copyfileobj(audio.file, tmp)
        tmp_path = Path(tmp.name)

    try:
        processor = AudioProcessor()
        lang = language if language != "Auto" else None
        transcript = processor.transcribe(tmp_path, language=lang)
        return {"transcript": transcript}
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="openai-whisper is not installed. Run: pip install openai-whisper",
        )
    except Exception as exc:
        logger.exception("Transcription failed")
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        tmp_path.unlink(missing_ok=True)


@app.post("/api/clone")
async def clone(
    ref_audio: UploadFile = File(...),
    ref_text: str = Form(""),
    text: str = Form(...),
    language: str = Form("English"),
    speed: float = Form(1.0),
    pitch: float = Form(0.0),
    temperature: float = Form(0.9),
    x_vector_only_mode: bool = Form(False),
    seed: Optional[int] = Form(None),
    model_name: str = Form(QwenTTSModel.DEFAULT_MODEL_NAME),
):
    """
    Generate speech in the uploaded reference voice.

    Returns a WAV audio file.
    """
    ref_suffix = Path(ref_audio.filename or "ref.wav").suffix or ".wav"

    with tempfile.NamedTemporaryFile(suffix=ref_suffix, delete=False) as ref_tmp:
        shutil.copyfileobj(ref_audio.file, ref_tmp)
        ref_path = Path(ref_tmp.name)

    out_path = Path(tempfile.mktemp(suffix=".wav"))

    try:
        model = get_model(model_name)
        model.generate_speech(
            text=text,
            output_path=out_path,
            ref_audio_path=ref_path,
            ref_text=ref_text or None,
            language=language,
            temperature=temperature,
            x_vector_only_mode=x_vector_only_mode,
            seed=seed,
        )

        processor = AudioProcessor()

        if pitch != 0.0:
            pitch_path = Path(tempfile.mktemp(suffix=".wav"))
            if processor.adjust_pitch(out_path, pitch_path, pitch):
                out_path.unlink(missing_ok=True)
                out_path = pitch_path
            else:
                pitch_path.unlink(missing_ok=True)

        if speed != 1.0:
            speed_path = Path(tempfile.mktemp(suffix=".wav"))
            if processor.adjust_speed(out_path, speed_path, speed):
                out_path.unlink(missing_ok=True)
                out_path = speed_path
            else:
                speed_path.unlink(missing_ok=True)

        audio_bytes = out_path.read_bytes()
        return Response(content=audio_bytes, media_type="audio/wav")

    except Exception as exc:
        logger.exception("Clone failed")
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        ref_path.unlink(missing_ok=True)
        out_path.unlink(missing_ok=True)

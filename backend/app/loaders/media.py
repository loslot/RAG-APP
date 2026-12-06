"""
Audio / video loader: ffmpeg -> faster-whisper transcript with timestamps.

Steps:
1. ffmpeg extracts the audio track as 16 kHz mono WAV (what Whisper expects).
2. faster-whisper turns speech into text segments, each with start/end time.
3. Segments are grouped into windows (default 60 s). Each window becomes one
   "page" whose label is a timestamp like "00:01:00–00:02:00", so answers
   can cite WHEN something was said.

Note: Whisper's Khmer accuracy is limited, especially with small models.
Set WHISPER_MODEL=large-v3 for better Khmer (slower, needs more RAM).
"""

import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from ..config import get_settings
from .base import LoadedDocument, LoaderError, Page, clean_text, format_timestamp


@lru_cache(maxsize=1)
def _get_whisper(model_name: str, device: str):
    """Load the Whisper model once (it is big) and reuse it."""
    from faster_whisper import WhisperModel  # lazy import: heavy library

    compute_type = "int8" if device in ("cpu", "auto") else "float16"
    return WhisperModel(model_name, device=device, compute_type=compute_type)


def _extract_audio(src: Path, dst: Path) -> None:
    if shutil.which("ffmpeg") is None:
        raise LoaderError("ffmpeg is not installed (needed for audio/video).")
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(src),
        "-vn",            # no video
        "-ac", "1",       # mono
        "-ar", "16000",   # 16 kHz
        str(dst),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise LoaderError(f"ffmpeg could not read '{src.name}': {result.stderr.strip()[:300]}")


def load_media(path: Path) -> LoadedDocument:
    settings = get_settings()
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        _extract_audio(path, wav)
        try:
            model = _get_whisper(settings.whisper_model, settings.whisper_device)
            # vad_filter skips silence -> faster, fewer hallucinated words
            segments, info = model.transcribe(str(wav), vad_filter=True)
            segments = list(segments)  # transcription actually runs here
        except LoaderError:
            raise
        except Exception as exc:
            raise LoaderError(f"Transcription failed for '{path.name}': {exc}") from exc

    window = settings.transcript_window_s
    groups: dict[int, list] = {}
    for seg in segments:
        if seg.text.strip():
            groups.setdefault(int(seg.start // window), []).append(seg)

    doc = LoadedDocument(file_name=path.name, file_type=path.suffix.lower().lstrip("."))
    for key in sorted(groups):
        segs = groups[key]
        start, end = segs[0].start, segs[-1].end
        text = clean_text(" ".join(s.text.strip() for s in segs))
        doc.pages.append(
            Page(
                text=text,
                page=0,
                label=f"{format_timestamp(start)}–{format_timestamp(end)}",
                start_sec=round(start, 1),
            )
        )

    if not doc.pages:
        raise LoaderError(f"No speech detected in '{path.name}'.")
    return doc

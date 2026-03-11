import shutil
import subprocess
from pathlib import Path
from typing import Optional
from uuid import uuid4


_SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".mp4"}


def save_audio_bytes(file_bytes: bytes, file_name: str, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    extension = Path(file_name).suffix.lower()
    if extension not in _SUPPORTED_EXTENSIONS:
        extension = ".webm"

    output_path = output_dir / f"{uuid4().hex}{extension}"
    with open(output_path, "wb") as file:
        file.write(file_bytes)
    return output_path


def preprocess_audio_file(input_path: Path, output_dir: Optional[Path] = None) -> Path:
    output_dir = output_dir or input_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        return input_path

    output_path = output_dir / f"{input_path.stem}_16k.wav"
    command = [
        ffmpeg_path,
        "-y",
        "-i",
        str(input_path),
        "-ac",
        "1",
        "-ar",
        "16000",
        "-af",
        "silenceremove=start_periods=1:start_silence=0.20:start_threshold=-45dB",
        str(output_path),
    ]

    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except Exception:
        return input_path

    if result.returncode != 0:
        return input_path

    if not output_path.exists() or output_path.stat().st_size == 0:
        return input_path

    return output_path

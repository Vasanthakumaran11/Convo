"""Audio upload, listing, streaming, and deletion endpoints."""

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_storage_backend
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.db.models import AudioFile, ProcessingJob
from app.db.session import get_db
from app.schemas.audio import AudioFileResponse, AudioListResponse
from app.schemas.common import APIResponse
from app.services.audio_preprocessing import AudioPreprocessingService
from app.storage.base import StorageBackend

router = APIRouter(prefix="/audio", tags=["Audio"])


def _to_audio_response(audio: AudioFile, db: Session) -> AudioFileResponse:
    latest_job = db.scalar(
        select(ProcessingJob)
        .where(ProcessingJob.audio_file_id == audio.id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(1)
    )
    return AudioFileResponse(
        id=audio.id,
        original_filename=audio.original_filename,
        mime_type=audio.mime_type,
        file_size_bytes=audio.file_size_bytes,
        duration_seconds=audio.duration_seconds,
        sample_rate=audio.sample_rate,
        channels=audio.channels,
        format=audio.format,
        source_type=audio.source_type,
        created_at=audio.created_at,
        latest_job_id=latest_job.id if latest_job else None,
        latest_job_status=latest_job.status if latest_job else None,
    )


@router.post("/upload", response_model=APIResponse[AudioFileResponse], status_code=status.HTTP_201_CREATED)
def upload_audio(
    file: UploadFile = File(...),
    source_type: str = Form(default="upload"),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage_backend),
) -> APIResponse[AudioFileResponse]:
    """Upload or submit a recorded audio file, validate it, and extract metadata."""
    settings = get_settings()
    filename = file.filename or "recording.webm"
    ext = Path(filename).suffix.lower() or ".bin"

    if source_type not in ("upload", "microphone"):
        raise ValidationError("source_type must be 'upload' or 'microphone'.")

    file.file.seek(0, 2)
    size_bytes = file.file.tell()
    file.file.seek(0)

    if size_bytes <= 0:
        raise ValidationError("Uploaded audio file is empty.")
    if size_bytes > settings.max_upload_size_bytes:
        raise ValidationError(
            f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB."
        )

    audio_id = str(uuid4())
    rel_path = f"raw/{audio_id}{ext}"
    stored_key = storage.save_file(file.file, rel_path)
    local_path = storage.get_local_path(stored_key)

    preproc = AudioPreprocessingService()
    if not preproc.has_audio_stream(local_path):
        storage.delete(stored_key)
        raise ValidationError(
            f"Unsupported or invalid audio file '{filename}'. No decodable audio stream found."
        )

    meta = preproc.extract_metadata(local_path)

    audio = AudioFile(
        id=audio_id,
        original_filename=filename,
        stored_path=stored_key,
        mime_type=file.content_type or "application/octet-stream",
        file_size_bytes=size_bytes,
        duration_seconds=meta.duration_seconds,
        sample_rate=meta.sample_rate,
        channels=meta.channels,
        format=meta.format,
        source_type=source_type,
    )
    db.add(audio)
    db.commit()
    db.refresh(audio)

    return APIResponse(
        data=_to_audio_response(audio, db),
        message="Audio uploaded successfully.",
    )


@router.get("", response_model=APIResponse[AudioListResponse])
def list_audio(db: Session = Depends(get_db)) -> APIResponse[AudioListResponse]:
    """List all uploaded and recorded audio files ordered by newest first."""
    rows = db.scalars(select(AudioFile).order_by(AudioFile.created_at.desc())).all()
    items = [_to_audio_response(row, db) for row in rows]
    return APIResponse(data=AudioListResponse(items=items, total=len(items)))


@router.get("/{audio_id}", response_model=APIResponse[AudioFileResponse])
def get_audio(audio_id: str, db: Session = Depends(get_db)) -> APIResponse[AudioFileResponse]:
    """Fetch metadata for a single audio file."""
    audio = db.get(AudioFile, audio_id)
    if not audio:
        raise NotFoundError("AudioFile", audio_id)
    return APIResponse(data=_to_audio_response(audio, db))


@router.get("/{audio_id}/stream")
def stream_audio(
    audio_id: str,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage_backend),
) -> FileResponse:
    """Serve audio file with Range support for browser waveform playback."""
    audio = db.get(AudioFile, audio_id)
    if not audio:
        raise NotFoundError("AudioFile", audio_id)
    browser_native = {"wav", "mp3", "ogg", "opus", "webm", "m4a", "aac", "flac"}
    if audio.format.lower() not in browser_native and audio.preprocessed_path:
        wav_path = storage.get_local_path(audio.preprocessed_path)
        if wav_path.is_file():
            return FileResponse(
                path=wav_path,
                media_type="audio/wav",
                filename=f"{Path(audio.original_filename).stem}.wav",
            )

    local_path = storage.get_local_path(audio.stored_path)
    if not local_path.is_file():
        raise NotFoundError("AudioFileBinary", audio_id)
    return FileResponse(
        path=local_path,
        media_type=audio.mime_type,
        filename=audio.original_filename,
    )


@router.delete("/{audio_id}", response_model=APIResponse[dict])
def delete_audio(
    audio_id: str,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage_backend),
) -> APIResponse[dict]:
    """Delete an audio file, its derived files, and database records."""
    audio = db.get(AudioFile, audio_id)
    if not audio:
        raise NotFoundError("AudioFile", audio_id)
    storage.delete(audio.stored_path)
    if audio.preprocessed_path:
        storage.delete(audio.preprocessed_path)
    db.delete(audio)
    db.commit()
    return APIResponse(data={"deleted_id": audio_id}, message="Audio deleted.")

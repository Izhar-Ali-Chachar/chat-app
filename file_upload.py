import uuid
from pathlib import Path

from fastapi import UploadFile, HTTPException, status

# Configuration
UPLOAD_DIRECTORY = Path("uploads")
UPLOAD_DIRECTORY.mkdir(exist_ok=True)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/mpeg", "video/ogg", "video/quicktime"}
ALLOWED_AUDIO_TYPES = {"audio/mpeg", "audio/wav", "audio/ogg", "audio/webm"}
ALLOWED_DOC_TYPES   = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
}

MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB


# Helpers

def get_file_type(mime_type: str) -> str | None:
    if mime_type in ALLOWED_IMAGE_TYPES:
        return "image"
    if mime_type in ALLOWED_VIDEO_TYPES:
        return "video"
    if mime_type in ALLOWED_AUDIO_TYPES:
        return "audio"
    if mime_type in ALLOWED_DOC_TYPES:
        return "file"
    return None


async def handle_file_upload(file: UploadFile, user_id: int) -> dict:
    """
    Read, validate, persist, and return metadata for an uploaded file.
    Raises HTTPException on any validation failure.
    """
    contents = await file.read()

    # Size check
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large (max 100 MB)",
        )

    # Type check
    mime_type = file.content_type or "application/octet-stream"
    file_type = get_file_type(mime_type)
    if not file_type:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported media type: {mime_type}",
        )

    # Build a unique filename and persist
    suffix = Path(file.filename).suffix if file.filename else ""
    unique_filename = f"{uuid.uuid4()}{suffix}"

    user_dir = UPLOAD_DIRECTORY / str(user_id)
    user_dir.mkdir(exist_ok=True)
    file_path = user_dir / unique_filename

    with open(file_path, "wb") as f:
        f.write(contents)

    return {
        "file_url": f"/uploads/{user_id}/{unique_filename}",
        "file_name": file.filename,
        "file_size": len(contents),
        "mime_type": mime_type,
        "file_type": file_type,
    }
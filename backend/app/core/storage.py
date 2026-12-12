import re
import uuid
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import HTTPException, status

from app.core.config import settings

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def ensure_storage_directories() -> None:
    for directory in (
        settings.upload_dir,
        settings.report_dir,
        settings.temp_dir,
        settings.model_dir,
        settings.preset_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def _sniff_image_extension(data: bytes) -> Optional[str]:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def validate_and_decode_image(
    data: bytes,
    original_filename: Optional[str],
    content_type: Optional[str],
) -> tuple[np.ndarray, str]:
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Uploaded image exceeds maximum allowed size ({settings.max_upload_bytes} bytes).",
        )

    ext = Path(original_filename or "").suffix.lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file extension. Allowed formats: JPG, JPEG, PNG, WEBP.",
        )

    if content_type and content_type.lower() not in ALLOWED_MIME_TYPES:
        # Still verify magic bytes; reject clearly non-image MIME types
        if not content_type.lower().startswith("image/"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported MIME type. Expected an image payload.",
            )

    sniffed_ext = _sniff_image_extension(data)
    if not sniffed_ext:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match a valid JPG, PNG, or WEBP signature.",
        )

    np_arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to decode uploaded image bytes.",
        )

    return img, sniffed_ext


def generate_safe_upload_path(ext: str) -> tuple[str, Path]:
    ensure_storage_directories()
    safe_ext = ext if ext in ALLOWED_IMAGE_EXTENSIONS else ".jpg"
    filename = f"{uuid.uuid4().hex}{safe_ext}"
    return filename, (settings.upload_dir / filename).resolve()


def resolve_safe_storage_file(base_dir: Path, filename: str) -> Path:
    if not filename or not _SAFE_FILENAME_RE.match(filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / filename).resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path traversal rejected.",
        ) from exc
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested file not found.",
        )
    return candidate

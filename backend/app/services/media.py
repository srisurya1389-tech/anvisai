import hashlib
import uuid
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image

from ..config import get_settings
from ..models import MediaFile
from ..timeutil import utcnow
from .runtime import get_runtime
from .storage import GCSStorageBackend, LocalStorageBackend, get_storage_backend

EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def detect_image_type(head: bytes) -> str | None:
    """Magic-byte detection; the client-supplied content type is ignored."""
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def read_upload(upload: UploadFile) -> tuple[bytes, str]:
    s = get_settings()
    data = upload.file.read(s.max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "Empty file")
    if len(data) > s.max_upload_bytes:
        raise HTTPException(413, f"File exceeds the {s.max_upload_bytes // (1024 * 1024)} MB limit")
    ctype = detect_image_type(data[:16])
    if ctype is None:
        raise HTTPException(415, "Only JPEG, PNG or WEBP images are accepted")
    try:
        with Image.open(BytesIO(data)) as img:
            img.verify()
    except Exception:
        raise HTTPException(400, "File is not a valid image")
    return data, ctype


def store_media(db, report_id: int, data: bytes, ctype: str, storage=None) -> MediaFile:
    name = uuid.uuid4().hex + EXT[ctype]  # server-generated name; no user input in paths
    digest = hashlib.sha256(data).hexdigest()
    backend = storage or get_storage_backend()
    stored = backend.save(
        name,
        data,
        ctype,
        metadata={"report_id": str(report_id), "sha256": digest, "uploaded_at": utcnow().isoformat()},
    )
    try:
        signature = get_runtime().visual.signature(data).to_dict()
    except Exception:
        signature = None
    media = MediaFile(
        report_id=report_id,
        storage_name=name,
        storage_backend=stored.backend,
        object_key=stored.object_key,
        content_type=ctype,
        size_bytes=len(data),
        sha256=digest,
        signature_json=signature,
        created_at=utcnow(),
    )
    db.add(media)
    return media


def read_media_bytes(media: MediaFile, storage=None) -> bytes | None:
    backend = storage or get_storage_backend()
    key = media.object_key or media.storage_name
    data = backend.read(key)
    if data is None and media.storage_backend == "local" and isinstance(backend, GCSStorageBackend):
        data = LocalStorageBackend(get_settings().upload_dir).read(media.storage_name)
    return data


def delete_media_object(media: MediaFile, storage=None) -> bool:
    backend = storage or get_storage_backend()
    key = media.object_key or media.storage_name
    return backend.delete(key)


def media_path(media: MediaFile) -> Path:
    return Path(get_settings().upload_dir) / media.storage_name

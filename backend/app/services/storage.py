"""Object storage abstraction supporting local disk and Google Cloud Storage (GCS)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..config import get_settings
from ..logging_config import get_logger

log = get_logger("storage")


@dataclass
class StoredObject:
    backend: str
    object_key: str
    size_bytes: int
    content_type: str


class StorageBackend(Protocol):
    name: str

    def save(self, key: str, data: bytes, content_type: str, metadata: dict[str, str] | None = None) -> StoredObject: ...

    def read(self, key: str) -> bytes | None: ...

    def exists(self, key: str) -> bool: ...

    def delete(self, key: str) -> bool: ...

    def metadata(self, key: str) -> dict | None: ...


class LocalStorageBackend:
    name = "local"

    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        safe = key.replace("\\", "/").lstrip("/")
        if not safe or ".." in Path(safe).parts:
            raise ValueError("Invalid storage object key")
        root = self.root.resolve()
        candidate = (root / safe).resolve()
        if candidate != root and root not in candidate.parents:
            raise ValueError("Storage key escapes upload directory")
        return candidate

    def save(self, key: str, data: bytes, content_type: str, metadata: dict[str, str] | None = None) -> StoredObject:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return StoredObject(backend=self.name, object_key=key, size_bytes=len(data), content_type=content_type)

    def read(self, key: str) -> bytes | None:
        path = self._path(key)
        return path.read_bytes() if path.is_file() else None

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def delete(self, key: str) -> bool:
        path = self._path(key)
        if path.is_file():
            path.unlink()
            return True
        return False

    def metadata(self, key: str) -> dict | None:
        path = self._path(key)
        if not path.is_file():
            return None
        stat = path.stat()
        return {"backend": self.name, "key": key, "size_bytes": stat.st_size}


class GCSStorageBackend:
    """Google Cloud Storage backend using google-cloud-storage Client."""

    name = "gcs"

    def __init__(self, bucket_name: str, prefix: str = "uploads/", client=None):
        if not bucket_name:
            raise ValueError("GCS_BUCKET must be set when STORAGE_BACKEND=gcs")
        if client is None:
            from google.cloud import storage

            client = storage.Client()
        self.client = client
        self.bucket = client.bucket(bucket_name)
        self.prefix = prefix.strip("/") + "/" if prefix.strip("/") else ""

    def _blob_name(self, key: str) -> str:
        clean = key.lstrip("/")
        return clean if clean.startswith(self.prefix) else f"{self.prefix}{clean}"

    def save(self, key: str, data: bytes, content_type: str, metadata: dict[str, str] | None = None) -> StoredObject:
        blob_name = self._blob_name(key)
        blob = self.bucket.blob(blob_name)
        blob.cache_control = "private, max-age=300"
        if metadata:
            blob.metadata = metadata
        blob.upload_from_string(data, content_type=content_type)
        return StoredObject(backend=self.name, object_key=blob_name, size_bytes=len(data), content_type=content_type)

    def read(self, key: str) -> bytes | None:
        blob = self.bucket.blob(self._blob_name(key))
        if not blob.exists():
            return None
        return blob.download_as_bytes()

    def exists(self, key: str) -> bool:
        return self.bucket.blob(self._blob_name(key)).exists()

    def delete(self, key: str) -> bool:
        blob = self.bucket.blob(self._blob_name(key))
        if not blob.exists():
            return False
        blob.delete()
        return True

    def metadata(self, key: str) -> dict | None:
        blob = self.bucket.blob(self._blob_name(key))
        if not blob.exists():
            return None
        blob.reload()
        return {
            "backend": self.name,
            "bucket": self.bucket.name,
            "key": blob.name,
            "content_type": blob.content_type,
            "size_bytes": blob.size,
            "metadata": dict(blob.metadata or {}),
        }


def get_storage_backend() -> StorageBackend:
    s = get_settings()
    if s.storage_backend.lower() == "gcs":
        try:
            return GCSStorageBackend(s.gcs_bucket, s.gcs_prefix)
        except Exception as exc:
            if s.app_env == "production":
                raise RuntimeError(f"GCS storage init failed in production: {type(exc).__name__}") from exc
            log.error("GCS storage init failed (%s); falling back to local disk", type(exc).__name__)
    return LocalStorageBackend(s.upload_dir)

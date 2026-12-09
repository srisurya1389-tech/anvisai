"""Versioned model checkpoint management for Fusion and GNN checkpoints."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def save_checkpoint_metadata(checkpoint_path: str | Path, metadata: dict) -> Path:
    path = Path(checkpoint_path)
    meta_path = Path(f"{path}.meta.json")
    payload = dict(metadata)
    payload.setdefault("saved_at", datetime.now(timezone.utc).isoformat())
    payload.setdefault("checkpoint_file", path.name)
    meta_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return meta_path


def load_checkpoint_metadata(checkpoint_path: str | Path) -> dict | None:
    meta_path = Path(f"{checkpoint_path}.meta.json")
    if not meta_path.is_file():
        return None
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def list_checkpoints(directory: str | Path) -> list[dict]:
    root = Path(directory)
    if not root.is_dir():
        return []
    out: list[dict] = []
    for pt in sorted(root.glob("*.pt")):
        meta = load_checkpoint_metadata(pt) or {}
        out.append({
            "file": pt.name,
            "path": str(pt),
            "size_bytes": pt.stat().st_size,
            "metadata": meta,
        })
    return out

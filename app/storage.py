"""Path confinement and atomic writes. Data-relative keys survive relocation."""
import json
import os
from pathlib import Path, PureWindowsPath
import tempfile
from threading import RLock
from fastapi import HTTPException
from app.config import DATA_DIR

storage_lock = RLock()


def contained_path(root, *parts) -> Path:
    root = Path(root).resolve()
    target = root.joinpath(*parts).resolve()
    if not target.is_relative_to(root):
        raise HTTPException(400, "文件路径不合法")
    return target


def storage_key(path) -> str:
    path = contained_path(DATA_DIR, path)
    return path.relative_to(DATA_DIR).as_posix()


def resolve_storage_path(value: str, root=None) -> Path:
    """Legacy absolute paths are tolerated only within the data directory."""
    value = str(value or "")
    normalized = value.replace("\\", "/")
    path = Path(normalized)
    if path.is_absolute() or PureWindowsPath(value).is_absolute():
        candidate = path.resolve() if path.is_absolute() else None
        if candidate is None or not candidate.is_relative_to(DATA_DIR):
            if "/data/" not in normalized:
                raise HTTPException(400, "资源不在应用数据目录内")
            candidate = contained_path(DATA_DIR, normalized.rsplit("/data/", 1)[1])
    else:
        candidate = contained_path(DATA_DIR, normalized)
    return contained_path(root or DATA_DIR, candidate)


def atomic_json(path, payload) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, staging = tempfile.mkstemp(prefix=".write-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(staging, path)
    finally:
        if os.path.exists(staging):
            os.unlink(staging)


def portable_metadata(value, key=''):
    """Normalize artifact paths only; never rewrite document/prompt text."""
    if isinstance(value, dict):
        return {name: portable_metadata(item, name if key != 'artifacts' else 'file_path')
                for name, item in value.items()}
    if isinstance(value, list):
        return [portable_metadata(item, key) for item in value]
    if isinstance(value, str) and key in {'filepath', 'file_path'} and value:
        try:
            return storage_key(resolve_storage_path(value))
        except HTTPException:
            return ''
    return value

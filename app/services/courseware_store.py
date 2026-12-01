import json
import os
from datetime import datetime
from typing import Any, Dict

from app.config import COURSEWARE_MANIFEST_DIR
from fastapi import HTTPException
from app.storage import atomic_json, storage_lock, portable_metadata


def _manifest_path(courseware_id: str) -> str:
    safe_id = os.path.basename(str(courseware_id or "").strip())
    if not safe_id or len(safe_id) > 180 or any(ch in str(courseware_id) for ch in ('/', '\\', '..', ':', '\x00')):
        raise HTTPException(400, "课件 ID 不合法")
    return os.path.join(COURSEWARE_MANIFEST_DIR, f"{safe_id}.json")


def manifest_owner(manifest: Dict[str, Any]) -> str:
    meta = manifest.get("generation_meta", {}) or {}
    return str(meta.get("username") or meta.get("owner") or "").strip()


def can_access_manifest(manifest: Dict[str, Any], username: str) -> bool:
    owner = manifest_owner(manifest)
    return bool(owner and username and owner == username and not manifest.get('deletion_pending'))


def ensure_courseware_access(courseware_id: str, username: str) -> Dict[str, Any]:
    manifest = load_manifest(courseware_id)
    if not can_access_manifest(manifest, username):
        raise HTTPException(403, "无权访问该课件；历史无归属资料需由本机维护者迁移")
    return manifest


def load_manifest(courseware_id: str) -> Dict[str, Any]:
    path = _manifest_path(courseware_id)
    if not os.path.exists(path):
        return {"courseware_id": courseware_id, "artifacts": {}}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "artifacts" not in data or not isinstance(data["artifacts"], dict):
        data["artifacts"] = {}
    return data


def save_manifest(courseware_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    os.makedirs(COURSEWARE_MANIFEST_DIR, exist_ok=True)
    payload["courseware_id"] = courseware_id
    payload["updated_at"] = datetime.utcnow().isoformat()
    payload["schema_version"] = 2
    payload = portable_metadata(payload)
    with storage_lock:
        atomic_json(_manifest_path(courseware_id), payload)
    return payload


def update_manifest(courseware_id: str, **updates: Any) -> Dict[str, Any]:
    with storage_lock:
        return _update_manifest(courseware_id, **updates)


def _update_manifest(courseware_id: str, **updates: Any) -> Dict[str, Any]:
    manifest = load_manifest(courseware_id)
    for key, value in updates.items():
        if key == "artifacts" and isinstance(value, dict):
            manifest.setdefault("artifacts", {}).update(value)
        elif key == "generation_meta" and isinstance(value, dict):
            current_meta = manifest.get("generation_meta") if isinstance(manifest.get("generation_meta"), dict) else {}
            current_meta.update(value)
            manifest["generation_meta"] = current_meta
        elif isinstance(value, dict) and isinstance(manifest.get(key), dict):
            manifest[key].update(value)
        else:
            manifest[key] = value
    return save_manifest(courseware_id, manifest)

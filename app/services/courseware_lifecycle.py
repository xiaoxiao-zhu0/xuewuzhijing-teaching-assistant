"""Explicit, resumable deletion limited to a courseware's own file namespace."""
from pathlib import Path
import json
from fastapi import HTTPException
from app.config import COURSEWARE_DIR, COURSEWARE_MANIFEST_DIR
from app.services.courseware_store import load_manifest, manifest_owner, save_manifest, _manifest_path
from app.storage import contained_path, storage_lock


def list_owned_courseware(username):
    items = []
    for path in Path(COURSEWARE_MANIFEST_DIR).glob('*.json'):
        try:
            item = json.loads(path.read_text(encoding='utf-8'))
            if manifest_owner(item) == username:
                items.append({'courseware_id': item['courseware_id'], 'title': item.get('title', path.stem),
                    'updated_at': item.get('updated_at', ''), 'revision': item.get('edit_revision', 0),
                    'status': 'deletion_pending' if item.get('deletion_pending') else 'ready'})
        except (OSError, ValueError, KeyError):
            continue
    return sorted(items, key=lambda item: item['updated_at'], reverse=True)


def delete_courseware(courseware_id, username):
    with storage_lock:
        manifest = load_manifest(courseware_id)
        if manifest_owner(manifest) != username:
            raise HTTPException(404, '课件不存在')
        # Validate ID before using it as a glob pattern.
        if any(c in courseware_id for c in '*?[]'):
            raise HTTPException(400, '课件编号不合法')
        manifest['deletion_pending'] = True
        save_manifest(courseware_id, manifest)
        paths = list(Path(COURSEWARE_DIR).glob(courseware_id + '.*'))
        for category in ('revisions', 'previews'):
            paths.extend(contained_path(COURSEWARE_DIR, category, courseware_id).rglob('*'))
        complete = True
        for path in paths:
            path = contained_path(COURSEWARE_DIR, path)
            if path.is_file():
                try: path.unlink(missing_ok=True)
                except OSError: complete = False
        if complete:
            try: Path(_manifest_path(courseware_id)).unlink(missing_ok=True)
            except OSError: complete = False
        return complete


def retry_pending_courseware():
    for path in Path(COURSEWARE_MANIFEST_DIR).glob('*.json'):
        try:
            item = json.loads(path.read_text(encoding='utf-8'))
            if item.get('deletion_pending') and manifest_owner(item):
                delete_courseware(item['courseware_id'], manifest_owner(item))
        except Exception:
            continue

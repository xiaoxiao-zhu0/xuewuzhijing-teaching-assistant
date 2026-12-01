"""Owner-scoped, optimistic slide edits with immutable PPT revisions."""
from copy import deepcopy
from pathlib import Path
import uuid
from fastapi import HTTPException
from app.config import COURSEWARE_DIR
from app.storage import storage_key, storage_lock
from app.services.courseware_store import ensure_courseware_access, save_manifest


def edit_courseware(courseware_id, username, expected_revision, transform, description):
    from app.services.ppt_generator import ppt_generator
    with storage_lock:
        manifest = ensure_courseware_access(courseware_id, username)
        from app.services.storage_budget import assert_storage_available
        assert_storage_available(username, 2 * 1024 * 1024)
        revision = manifest.get('edit_revision', 0)
        if expected_revision != revision:
            raise HTTPException(409, '课件已被其他操作更新，请刷新后重试')
        history = manifest.get('edit_history', [])
        if len(history) >= 50:
            raise HTTPException(409, '已保存 50 次编辑，请另建课件后继续，历史版本会保留')
        outline = deepcopy(manifest.get('ppt_outline', {}))
        if not outline.get('slides'):
            raise HTTPException(422, '当前课件没有可编辑页面')
        new_outline = transform(deepcopy(outline), history)
        if not new_outline.get('slides'):
            raise HTTPException(422, '至少需要保留一页')
        output = Path(COURSEWARE_DIR) / 'revisions' / courseware_id / f'{revision + 1}_{uuid.uuid4().hex}.pptx'
        output.parent.mkdir(parents=True, exist_ok=True)
        try:
            # Rendering exact outlines avoids modifying unselected slides via
            # the general generator's template and teaching-depth heuristics.
            ppt_generator._create_presentation(new_outline).save(str(output))
            ppt_generator._validate_pptx(str(output))
            history = history + [{'revision': revision, 'saved_at': manifest.get('updated_at'),
                'ppt_outline': outline, 'ppt': manifest.get('artifacts', {}).get('ppt')}]
            manifest.update(ppt_outline=new_outline, edit_revision=revision + 1, edit_history=history,
                            last_edit=description, preview_images=[], preview_revision=None)
            manifest.setdefault('artifacts', {})['ppt'] = storage_key(output)
            save_manifest(courseware_id, manifest)
        except Exception:
            output.unlink(missing_ok=True)
            raise
        return manifest


def edit_slide(courseware_id, username, expected_revision, index, title, content, notes):
    def transform(outline, history):
        if not 0 <= index < len(outline['slides']):
            raise HTTPException(422, '页码超出范围')
        slide = dict(outline['slides'][index])
        slide.update(title=title, content=content, notes=notes)
        outline['slides'][index] = slide
        return outline
    return edit_courseware(courseware_id, username, expected_revision, transform, f'修改第 {index + 1} 页')


def restore_version(courseware_id, username, expected_revision, revision):
    def transform(outline, history):
        source = next((h for h in history if h['revision'] == revision), None)
        if source is None:
            raise HTTPException(404, '版本不存在')
        return deepcopy(source['ppt_outline'])
    return edit_courseware(courseware_id, username, expected_revision, transform, f'恢复版本 {revision}')

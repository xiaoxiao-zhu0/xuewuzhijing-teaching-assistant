from app.security import request_username
from app.storage import portable_metadata
from fastapi import APIRouter, Body, HTTPException, Request
from pydantic import BaseModel, Field
import jwt

from app.routers.auth import ALGORITHM, SECRET_KEY
from app.services.courseware_store import can_access_manifest, load_manifest

router = APIRouter()


@router.get('/courseware')
def owned_courseware(request: Request):
    from app.services.courseware_lifecycle import list_owned_courseware
    return {'code': 0, 'data': list_owned_courseware(request_username(request))}


@router.delete('/courseware/{courseware_id}')
def remove_courseware(courseware_id: str, request: Request):
    from app.services.courseware_lifecycle import delete_courseware
    complete = delete_courseware(courseware_id, request_username(request))
    return {'code': 0, 'data': {'status': 'deleted' if complete else 'deletion_pending'},
            'message': '已删除课件文件、版本和预览；原始资料、独立关联资源、备份及已下载副本需分别处理' if complete else '部分文件被占用，课件已禁止访问，可重试删除或重启后自动重试'}


class SlideEdit(BaseModel):
    expected_revision: int = Field(ge=0)
    slide_index: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=200)
    content: list[str] = Field(max_length=40)
    notes: str = Field(default='', max_length=8000)


@router.put('/courseware/{courseware_id}/slide')
def update_slide(courseware_id: str, data: SlideEdit, request: Request):
    if any(len(s) > 3000 for s in data.content):
        raise HTTPException(422, '单条要点过长')
    from app.services.courseware_editor import edit_slide
    edit_slide(courseware_id, request_username(request), data.expected_revision, data.slide_index,
               data.title, data.content, data.notes)
    return preview_courseware(courseware_id, request)


@router.get('/courseware/{courseware_id}/versions')
def versions(courseware_id: str, request: Request):
    from app.services.courseware_store import ensure_courseware_access
    manifest = ensure_courseware_access(courseware_id, request_username(request))
    return {'code': 0, 'data': {'revision': manifest.get('edit_revision', 0),
        'versions': [{'revision': h['revision'], 'saved_at': h.get('saved_at')} for h in manifest.get('edit_history', [])]}}


@router.post('/courseware/{courseware_id}/restore')
def restore(courseware_id: str, request: Request, expected_revision: int = Body(..., ge=0), revision: int = Body(..., ge=0)):
    from app.services.courseware_editor import restore_version
    restore_version(courseware_id, request_username(request), expected_revision, revision)
    return preview_courseware(courseware_id, request)


def _extract_username(request: Request) -> str:
    return request_username(request)


@router.get('/courseware/preview/{courseware_id}')
def preview_courseware(courseware_id: str, request: Request):
    manifest = load_manifest(courseware_id)
    artifacts = manifest.get('artifacts', {}) or {}
    ppt_outline = manifest.get('ppt_outline')
    lesson_plan = manifest.get('lesson_plan')
    case_analysis = manifest.get('case_analysis')
    animations = manifest.get('animations', []) or []
    games = manifest.get('games', []) or []
    interactive_content = manifest.get('interactive_content', []) or []
    simulate_class = manifest.get('simulate_class')

    if not artifacts and not ppt_outline and not lesson_plan and not case_analysis and not simulate_class:
        raise HTTPException(status_code=404, detail='未找到对应课件')

    if not can_access_manifest(manifest, _extract_username(request)):
        raise HTTPException(status_code=403, detail='无权访问该课件')

    # 将预览图片名称转换为完整URL
    preview_image_names = manifest.get('preview_images', []) or []
    preview_image_urls = [
        f"/api/ppt/preview_image/{courseware_id}/{image_name}"
        for image_name in preview_image_names
    ]

    return {
        'code': 0,
        'data': {
            'courseware_id': courseware_id,
            'title': manifest.get('title') or courseware_id,
            'updated_at': manifest.get('updated_at'),
            'artifacts': portable_metadata({'artifacts': artifacts})['artifacts'],
            'ppt_outline': ppt_outline,
            'lesson_plan': lesson_plan,
            'case_analysis': case_analysis,
            'animations': animations,
            'games': games,
            'interactive_content': portable_metadata(interactive_content),
            'preview_images': preview_image_urls,
            'preview_image_urls': preview_image_urls,
            'simulate_class': simulate_class,
            'generation_meta': manifest.get('generation_meta', {}),
            'edit_revision': manifest.get('edit_revision', 0),
            'last_edit': manifest.get('last_edit', ''),
        },
    }

"""Authenticated interactive assets. Files are always served in an opaque sandbox."""
from pathlib import Path
import json
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from app.config import COURSEWARE_DIR, COURSEWARE_MANIFEST_DIR, UPLOAD_DIR
from app.database import SessionLocal
from app.models.upload_asset import UploadAsset
from app.security import request_username
from app.services.courseware_store import ensure_courseware_access, manifest_owner
from app.services.interactive_content_service import interactive_service
from app.storage import contained_path, resolve_storage_path, portable_metadata

router = APIRouter()


class GameGenerateRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=2000)
    game_type: str = "quiz"
    difficulty: str = "medium"
    question_count: int = Field(5, ge=1, le=20)
    courseware_id: str
    slide_title: str = ""


class PPTContentRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=2000)
    content_type: str = "quiz"
    courseware_id: str
    slide_title: str = ""


class AttachAssetRequest(BaseModel):
    courseware_id: str
    asset_id: str
    asset_type: str = "html"
    topic: str = ""
    slide_title: str = ""


@router.post("/interactive/game")
def generate_game(request: GameGenerateRequest, http_request: Request):
    ensure_courseware_access(request.courseware_id, request_username(http_request))
    result = interactive_service.generate_html5_game(**request.model_dump())
    return {"code": 0, "data": portable_metadata(result)}


@router.post("/interactive/ppt-content")
def generate_ppt_content(request: PPTContentRequest, http_request: Request):
    ensure_courseware_access(request.courseware_id, request_username(http_request))
    if request.content_type != "quiz":
        raise HTTPException(400, "当前仅支持互动习题")
    return {"code": 0, "data": portable_metadata(interactive_service.get_interactive_content_for_ppt(**request.model_dump()))}


@router.post("/interactive/attach")
def attach_interactive_asset(request: AttachAssetRequest, http_request: Request):
    username = request_username(http_request)
    ensure_courseware_access(request.courseware_id, username)
    with SessionLocal() as db:
        asset = db.query(UploadAsset).filter_by(id=request.asset_id, username=username).first()
        if asset is None:
            raise HTTPException(404, "资源不存在或不属于当前账号")
        source = resolve_storage_path(asset.storage_key, UPLOAD_DIR)
    result = interactive_service.attach_existing_asset(request.courseware_id, str(source), request.asset_type,
        request.topic, request.slide_title, username=username)
    if result.get("code") != 0:
        raise HTTPException(400, result.get("message", "资源绑定失败"))
    return portable_metadata(result)


def owned_interactive(username):
    items = []
    for path in Path(COURSEWARE_MANIFEST_DIR).glob('*.json'):
        try:
            manifest = json.loads(path.read_text(encoding='utf-8'))
        except (ValueError, OSError):
            continue
        if manifest_owner(manifest) != username:
            continue
        for item in manifest.get('interactive_content', []) or []:
            filename = item.get('filename') or Path(item.get('filepath', '')).name
            if filename:
                items.append({'filename': filename, 'url': f'/interactive/{filename}',
                              'courseware_id': manifest.get('courseware_id')})
    return items


@router.get("/interactive/list")
def list_interactive_content(request: Request):
    return {"code": 0, "data": owned_interactive(request_username(request))}


def serve_interactive(filename: str, request: Request):
    if not any(item['filename'] == filename for item in owned_interactive(request_username(request))):
        raise HTTPException(404, "互动资源不存在或无权访问")
    path = contained_path(Path(COURSEWARE_DIR) / 'interactive', filename)
    if not path.is_file():
        raise HTTPException(404, "互动资源不存在")
    return FileResponse(path, headers={
        'Content-Security-Policy': "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'; sandbox allow-scripts",
        'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'private, no-store', 'Referrer-Policy': 'no-referrer'})

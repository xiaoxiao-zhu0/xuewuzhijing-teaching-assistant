from app.security import request_username
from typing import Any, Dict

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
import jwt

from app.routers.auth import ALGORITHM, SECRET_KEY
from app.services.file_parse_service import extract_text_from_file, save_upload_bytes
from app.config import MAX_UPLOAD_BYTES
from app.database import SessionLocal
from app.models.upload_asset import UploadAsset
from app.storage import storage_key
from app.storage import resolve_storage_path
from app.storage import storage_lock
from app.services.asset_lifecycle import finish_delete
import uuid
from starlette.concurrency import run_in_threadpool

router = APIRouter()


@router.get('/storage/status')
def storage_status(request: Request):
    from app.services.storage_budget import storage_usage
    return {'code': 0, 'data': storage_usage(request_username(request))}


@router.get('/file/assets')
def list_assets(request: Request):
    with SessionLocal() as db:
        assets = db.query(UploadAsset).filter_by(username=request_username(request)).order_by(UploadAsset.created_at.desc()).all()
        return {'code': 0, 'data': [{'asset_id': a.id, 'filename': a.filename, 'size': a.size,
            'created_at': a.created_at.isoformat() if a.created_at else None,
            'status': 'deletion_pending' if a.deletion_pending else 'ready'} for a in assets]}


@router.get('/file/assets/{asset_id}')
def download_asset(asset_id: str, request: Request):
    with SessionLocal() as db:
        asset = db.query(UploadAsset).filter_by(id=asset_id, username=request_username(request), deletion_pending=False).first()
        if not asset:
            raise HTTPException(404, '资源不存在')
        path = resolve_storage_path(asset.storage_key)
        if not path.is_file():
            raise HTTPException(404, '文件不存在')
        return FileResponse(path, filename=asset.filename, media_type='application/octet-stream',
                            headers={'Content-Security-Policy': "sandbox", 'X-Content-Type-Options': 'nosniff'})


@router.delete('/file/assets/{asset_id}')
def delete_asset(asset_id: str, request: Request):
    with storage_lock, SessionLocal() as db:
        asset = db.query(UploadAsset).filter_by(id=asset_id, username=request_username(request)).first()
        if not asset:
            raise HTTPException(404, '资源不存在')
        asset.deletion_pending = True
        db.commit()
        from app.services.retrieval_service import clear_retrieval_cache
        clear_retrieval_cache()
        complete = finish_delete(db, asset)
        return {'code': 0, 'data': {'status': 'deleted' if complete else 'deletion_pending'},
                'message': '已删除上传原件；课件副本、导出和备份需单独处理' if complete else '文件被占用，已禁止使用；可重试删除，重启也会重试'}


def _extract_username(request: Request) -> str:
    return request_username(request)


@router.post("/file/parse")
async def parse_file(request: Request, file: UploadFile = File(...)) -> Dict[str, Any]:
    """
    上传并解析文件，返回保存路径与抽取文本（供前端聊天「上传并分析」）。
    """
    try:
        username = request_username(request)
        raw = await file.read(MAX_UPLOAD_BYTES + 1)
        if not raw:
            raise HTTPException(status_code=400, detail="空文件")

        file_path = await run_in_threadpool(save_upload_bytes, file.filename or "upload", raw, username)
        try:
            content, hint = await run_in_threadpool(extract_text_from_file, file_path)
            asset_id = uuid.uuid4().hex
            with SessionLocal() as db:
                db.add(UploadAsset(id=asset_id, username=username, storage_key=storage_key(file_path), filename=file.filename or 'upload', size=len(raw), parsed_content=content))
                db.commit()
        except Exception:
            from pathlib import Path
            Path(file_path).unlink(missing_ok=True)
            raise

        return {
            "code": 0,
            "data": {
                "asset_id": asset_id,
                "filename": file.filename,
                "content": content[:3000],
                "extracted_chars": len(content),
                "preview_only": len(content) > 3000,
                "hint": hint,
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

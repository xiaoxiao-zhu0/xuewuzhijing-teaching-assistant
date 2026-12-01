from app.security import request_username
import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
import jwt

from app.routers.auth import ALGORITHM, SECRET_KEY
from app.services.courseware_store import can_access_manifest, load_manifest
from app.services.export_service import export_service

router = APIRouter()


def _extract_username(request: Request) -> str:
    return request_username(request)


@router.get("/courseware/export/{courseware_id}")
def export_courseware(courseware_id: str, request: Request):
    try:
        manifest = load_manifest(courseware_id)
        if not can_access_manifest(manifest, _extract_username(request)):
            raise HTTPException(status_code=403, detail="无权访问该课件")
        from app.services.storage_budget import assert_storage_available
        files = export_service._collect_files(courseware_id)
        assert_storage_available(_extract_username(request), sum(os.path.getsize(p) for p in files) + 65536)
        response = export_service.export_courseware(courseware_id)
        if response.get("code") == 0:
            file_path = response.get("data", {}).get("file_path")
            if file_path and os.path.exists(file_path):
                return FileResponse(file_path, media_type="application/zip")
            raise HTTPException(status_code=404, detail="打包文件不存在")
        status_code = 404 if response.get("code") == 404 else 500
        raise HTTPException(status_code=status_code, detail=response.get("message", "导出失败"))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

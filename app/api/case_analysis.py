import os
from urllib.parse import unquote

from fastapi import APIRouter, Body, HTTPException, Request
from app.security import request_username
from app.services.courseware_store import ensure_courseware_access
from fastapi.responses import FileResponse

from app.config import COURSEWARE_DIR
from app.services.case_analysis_service import case_analysis_service

router = APIRouter()


def _safe_courseware_id(courseware_id: str) -> str:
    decoded = unquote(courseware_id or "").strip()
    if not decoded or "/" in decoded or "\\" in decoded or ".." in decoded:
        raise HTTPException(status_code=400, detail="课件 ID 不合法")
    return decoded


@router.post("/case-analysis/generate")
def generate_case_analysis(
    request: Request,
    courseware_id: str = Body(...),
    role: str = Body(default="teacher"),
    scenario: str = Body(default=""),
):
    ensure_courseware_access(courseware_id, request_username(request))
    try:
        return case_analysis_service.generate_case_analysis(courseware_id, role, scenario)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.get("/case-analysis/download/{courseware_id}")
def download_case_analysis(courseware_id: str, request: Request):
    courseware_id = _safe_courseware_id(courseware_id)
    ensure_courseware_access(courseware_id, request_username(request))
    path = os.path.join(COURSEWARE_DIR, f"{courseware_id}_case_analysis.docx")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="教学案例分析文档不存在")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"{courseware_id}_case_analysis.docx",
    )

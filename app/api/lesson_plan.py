from app.storage import portable_metadata
from app.security import request_username
import os
from urllib.parse import unquote
from typing import Optional

from fastapi import APIRouter, Body, HTTPException, Query, Request
from fastapi.responses import FileResponse
import jwt

from app.config import COURSEWARE_DIR
from app.routers.auth import ALGORITHM, SECRET_KEY
from app.services.courseware_store import can_access_manifest, load_manifest
from app.services.lesson_plan_generator import lesson_plan_generator

router = APIRouter()


def _safe_courseware_id(courseware_id: str) -> str:
    decoded = unquote(courseware_id or "").strip()
    if not decoded or "/" in decoded or "\\" in decoded or ".." in decoded:
        raise HTTPException(status_code=400, detail="课件 ID 不合法")
    return decoded


def _extract_username(request: Request) -> str:
    return request_username(request)


def _ensure_courseware_access(courseware_id: str, request: Request) -> None:
    manifest = load_manifest(courseware_id)
    if not can_access_manifest(manifest, _extract_username(request)):
        raise HTTPException(status_code=403, detail="无权访问该课件")


@router.post("/lessonplan/generate")
def generate_lesson_plan(
    request: Request,
    instruction: str = Body(default=None),
    content: str = Body(default=None),
    courseware_id: Optional[str] = Body(default=None),
    title: Optional[str] = Body(default=None),
    lesson_plan_data: Optional[dict] = Body(default=None),
    generation_meta: Optional[dict] = Body(default=None),
):
    try:
        if instruction is None and content is None:
            raise HTTPException(status_code=422, detail="instruction/content 不能为空")
        target_courseware_id = _safe_courseware_id(courseware_id) if courseware_id else None
        if target_courseware_id:
            _ensure_courseware_access(target_courseware_id, request)
        from app.services.generation_provenance import verified_meta
        meta = verified_meta(lesson_plan_data, generation_meta, _extract_username(request), 'lesson_proof')
        from app.services.storage_budget import assert_storage_available
        assert_storage_available(meta['username'], 1024 * 1024)
        return portable_metadata(lesson_plan_generator.generate_lesson_plan(
            instruction or "",
            content or "",
            target_courseware_id,
            title,
            lesson_plan_data,
            meta,
        ))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.post("/lessonplan/generate_legacy")
def generate_lesson_plan_legacy(
    request: Request,
    instruction: str,
    content: str,
    courseware_id: Optional[str] = Query(default=None),
    title: Optional[str] = Query(default=None),
):
    try:
        target = _safe_courseware_id(courseware_id) if courseware_id else None
        if target:
            _ensure_courseware_access(target, request)
        return portable_metadata(lesson_plan_generator.generate_lesson_plan(instruction, content, target, title,
            generation_meta={"username": request_username(request)}))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.post("/lessonplan/revise")
def revise_lesson_plan(
    request: Request,
    courseware_id: str = Body(...),
    feedback: str = Body(...),
):
    try:
        courseware_id = _safe_courseware_id(courseware_id)
        _ensure_courseware_access(courseware_id, request)
        return portable_metadata(lesson_plan_generator.revise_lesson_plan(courseware_id, feedback))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.get("/lessonplan/download/{courseware_id}")
def download_lesson_plan(courseware_id: str, request: Request):
    try:
        courseware_id = _safe_courseware_id(courseware_id)
        _ensure_courseware_access(courseware_id, request)
        lesson_plan_path = os.path.join(COURSEWARE_DIR, f"{courseware_id}.docx")
        if os.path.exists(lesson_plan_path):
            return FileResponse(
                lesson_plan_path,
                media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                filename=f"{courseware_id}.docx",
            )
        raise HTTPException(status_code=404, detail="教案文件不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

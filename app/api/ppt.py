from app.storage import portable_metadata
from app.security import request_username
import os
from urllib.parse import unquote

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from app.config import COURSEWARE_DIR, COURSEWARE_PREVIEW_DIR
from app.core.feedback_analyzer import feedback_analyzer
from app.services.courseware_store import ensure_courseware_access, load_manifest
from app.services.ppt_preview_service import ppt_preview_service
from app.services.ppt_preview_tasks import ppt_preview_tasks, preview_result
from app.services.ppt_generator import ppt_generator
from app.services.storage_budget import assert_storage_available

router = APIRouter()


def _safe_courseware_id(courseware_id: str) -> str:
    decoded = unquote(courseware_id or "").strip()
    if not decoded or "/" in decoded or "\\" in decoded or ".." in decoded:
        raise HTTPException(status_code=400, detail="课件 ID 不合法")
    return decoded


def _safe_preview_image_name(image_name: str) -> str:
    name = os.path.basename(unquote(image_name or "").strip())
    if not name or name != image_name or ".." in name or not name.lower().endswith(".png"):
        raise HTTPException(status_code=400, detail="预览图片名称不合法")
    return name


def _extract_username(request: Request) -> str:
    return request_username(request)


def _ensure_courseware_access(courseware_id: str, request: Request) -> None:
    ensure_courseware_access(courseware_id, _extract_username(request))


@router.post("/ppt/generate")
def generate_ppt(
    request: Request,
    instruction: str = Body(...),
    content: str = Body(...),
    conversation_history: list = Body(default=[]),
    teaching_elements: dict = Body(default=None),
    fusion_result: dict = Body(default=None),
    generation_meta: dict = Body(default=None),
):
    try:
        from app.services.generation_provenance import verified_meta
        payload = (fusion_result or {}).get('instruction_set', fusion_result)
        meta = verified_meta(payload, generation_meta, _extract_username(request))
        from app.services.storage_budget import assert_storage_available
        assert_storage_available(meta['username'], 2 * 1024 * 1024)
        return portable_metadata(ppt_generator.generate_ppt(instruction, content, conversation_history, teaching_elements, fusion_result, meta))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.post("/ppt/revise")
def revise_ppt(
    request: Request,
    courseware_id: str = Body(...),
    feedback: str = Body(...),
    expected_revision: int = Body(..., ge=0),
):
    try:
        courseware_id = _safe_courseware_id(courseware_id)
        _ensure_courseware_access(courseware_id, request)
        from app.config import LLM_MODE
        if LLM_MODE == 'offline':
            raise HTTPException(422, '离线模式请在全屏预览中选择页面并编辑，不会猜测修改页码')
        analyzer_result = feedback_analyzer.analyze_feedback(feedback)
        if analyzer_result.get('clarification_needed', True) or analyzer_result.get('confidence', 0) < 0.7:
            raise HTTPException(422, '修改目标不明确，请在全屏预览中选择页面并编辑')
        return portable_metadata(ppt_generator.revise_courseware(courseware_id, feedback, analyzer_result, expected_revision))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.get("/ppt/download/{courseware_id}")
def download_ppt(courseware_id: str, request: Request):
    try:
        decoded_id = _safe_courseware_id(courseware_id)
        _ensure_courseware_access(decoded_id, request)
        
        from app.storage import resolve_storage_path
        artifact = load_manifest(decoded_id).get('artifacts', {}).get('ppt')
        ppt_path = str(resolve_storage_path(artifact, COURSEWARE_DIR)) if artifact else os.path.join(COURSEWARE_DIR, f"{decoded_id}.pptx")
        
        if os.path.exists(ppt_path):
            return FileResponse(
                ppt_path,
                media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                filename=f"{decoded_id}.pptx"
            )
        
        raise HTTPException(status_code=404, detail=f"PPT文件不存在: {decoded_id}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.post("/ppt/preview/{courseware_id}")
def generate_ppt_preview(courseware_id: str, request: Request, force: bool = Body(default=False, embed=True)):
    return _prepare_preview(courseware_id, request, force, background=False)


@router.post("/ppt/preview/{courseware_id}/task", responses={202: {"description": "预览任务已接收"}})
def queue_ppt_preview(courseware_id: str, request: Request, force: bool = Body(default=False, embed=True)):
    return _prepare_preview(courseware_id, request, force, background=True)


def _prepare_preview(courseware_id: str, request: Request, force: bool, *, background: bool):
    try:
        courseware_id = _safe_courseware_id(courseware_id)
        username = _extract_username(request)
        manifest = ensure_courseware_access(courseware_id, username)
        revision, images = ppt_preview_service.preview_state(courseware_id, manifest)
        if images and not force:
            return {"code": 0, "data": preview_result(courseware_id, images)}
        assert_storage_available(username, 8 * 1024 * 1024)
        if background:
            task_id = ppt_preview_tasks.submit(courseware_id, username, revision, force)
            return JSONResponse(status_code=202, content={"code": 0, "data": {"task_id": task_id}})
        data = ppt_preview_service.export_preview_images(courseware_id, force=force, expected_revision=revision)
        return {"code": 0, "data": preview_result(courseware_id, data["image_names"])}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.get("/ppt/preview_image/{courseware_id}/{image_name}")
def get_ppt_preview_image(courseware_id: str, image_name: str, request: Request):
    try:
        courseware_id = _safe_courseware_id(courseware_id)
        _ensure_courseware_access(courseware_id, request)
        image_name = _safe_preview_image_name(image_name)
        image_path = os.path.join(COURSEWARE_PREVIEW_DIR, courseware_id, image_name)
        if not os.path.exists(image_path):
            raise HTTPException(status_code=404, detail="未找到预览图片")
        return FileResponse(image_path, media_type="image/png")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

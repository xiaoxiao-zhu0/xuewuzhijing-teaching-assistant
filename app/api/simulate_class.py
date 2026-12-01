from typing import Optional

from fastapi import APIRouter, Body, HTTPException, Request
from app.security import request_username
from app.services.courseware_store import ensure_courseware_access

from app.services.simulate_class_service import simulate_class_service

router = APIRouter()


@router.post('/simulate-class')
def simulate_class(
    request: Request,
    courseware_id: str = Body(...),
    duration: int = Body(default=45),
    teacher_message: Optional[str] = Body(default=''),
    role: str = Body(default='teacher'),
    scenario: str = Body(default=''),
):
    ensure_courseware_access(courseware_id, request_username(request))
    try:
        return simulate_class_service.simulate_class(courseware_id, duration, teacher_message or '', role, scenario)
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")


@router.post('/simulate-class/follow-up')
def simulate_class_follow_up(
    request: Request,
    courseware_id: str = Body(...),
    teacher_message: str = Body(...),
    duration: int = Body(default=45),
    role: str = Body(default='teacher'),
):
    ensure_courseware_access(courseware_id, request_username(request))
    try:
        return simulate_class_service.continue_simulation(courseware_id, teacher_message or '', duration, role)
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

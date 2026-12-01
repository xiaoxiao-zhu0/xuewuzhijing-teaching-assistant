from app.security import request_username
from fastapi import APIRouter, HTTPException, Request
from app.services.dashboard_service import dashboard_service

router = APIRouter()

@router.get("/dashboard/stats")
def get_stats(request: Request):
    """
    获取统计数据
    """
    try:
        stats = dashboard_service.get_stats(request_username(request))
        return {
            "code": 0,
            "data": stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")
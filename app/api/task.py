from fastapi import APIRouter, HTTPException, Request
from app.security import request_username
from app.services.task_service import task_service

router = APIRouter()

@router.get("/task/{task_id}")
def get_task_status(task_id: str, request: Request):
    """
    查询异步任务状态
    """
    try:
        task = task_service.get_task(task_id)
        if task and task.get("username") != request_username(request):
            raise HTTPException(403, "无权访问该任务")
        if task:
            return {
                "code": 0,
                "data": task
            }
        else:
            raise HTTPException(status_code=404, detail="任务不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

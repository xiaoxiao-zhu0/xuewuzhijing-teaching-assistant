from fastapi import APIRouter, HTTPException, Body
from typing import Dict, Any
from app.core.feedback_analyzer import feedback_analyzer

router = APIRouter()

@router.post("/feedback/analyze")
def analyze_feedback(feedback: str = Body(...), current_courseware: Dict[str, Any] = Body(default=None)):
    """
    分析用户修改意见
    """
    try:
        result = feedback_analyzer.analyze_feedback(feedback, current_courseware)
        return {
            "code": 0,
            "data": {
                "instruction": result
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

from fastapi import APIRouter, HTTPException, Body
from typing import List, Dict
from app.core.intent_extractor import intent_extractor

router = APIRouter()

@router.post("/intent/extract")
def extract_teaching_elements(conversation_history: List[Dict[str, str]] = Body(...)):
    """
    从对话历史中提取教学要素
    """
    try:
        elements = intent_extractor.extract_from_conversation(conversation_history)
        return {
            "code": 0,
            "data": {
                "elements": elements
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

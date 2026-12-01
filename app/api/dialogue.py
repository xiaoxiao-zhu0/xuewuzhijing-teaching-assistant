from fastapi import APIRouter, HTTPException
from typing import List, Dict
from app.services.dialogue_service import dialogue_service
from app.routers.auth import verify_token
from fastapi import Depends

router = APIRouter()

@router.get("/dialogue/list")
def get_dialogues(username: str = Depends(verify_token)):
    """
    获取对话列表
    """
    try:
        dialogues = dialogue_service.get_dialogues(username=username)
        return {
            "code": 0,
            "data": dialogues
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.get("/dialogue/detail/{dialogue_id}")
def get_dialogue_detail(dialogue_id: int, username: str = Depends(verify_token)):
    """
    获取对话详情
    """
    try:
        dialogue = dialogue_service.get_dialogue_detail(dialogue_id, username=username)
        if dialogue:
            return {
                "code": 0,
                "data": dialogue
            }
        else:
            raise HTTPException(status_code=404, detail="对话不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.delete("/dialogue/delete/{dialogue_id}")
def delete_dialogue(dialogue_id: int, username: str = Depends(verify_token)):
    """
    删除对话
    """
    try:
        success = dialogue_service.delete_dialogue(dialogue_id, username=username)
        if success:
            return {
                "code": 0,
                "message": "删除成功"
            }
        else:
            raise HTTPException(status_code=404, detail="对话不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

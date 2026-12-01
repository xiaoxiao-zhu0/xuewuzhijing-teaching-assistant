from typing import Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from app.routers.auth import verify_token
from app.services.knowledge_service import knowledge_service

router = APIRouter()

@router.get("/knowledge/list")
def get_knowledge_list(username: str = Depends(verify_token)):
    """
    获取知识库列表
    """
    try:
        knowledge_list = knowledge_service.get_knowledge_list(username=username)
        return {
            "code": 0,
            "data": knowledge_list
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.post("/knowledge/upload")
def upload_knowledge(
    file: UploadFile = File(...),
    username: str = Depends(verify_token),
):
    """
    上传知识文件
    """
    try:
        knowledge = knowledge_service.upload_knowledge(file, username=username)
        if knowledge:
            return {
                "code": 0,
                "data": knowledge
            }
        else:
            raise HTTPException(status_code=500, detail="上传失败")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.post("/knowledge/search")
def search_knowledge(
    query: str = Form(...),
    knowledgeId: Optional[int] = Form(None),
    username: str = Depends(verify_token),
):
    """
    搜索知识；knowledgeId 为空时在全部条目中按关键词搜索
    """
    try:
        results = knowledge_service.search_knowledge(query, knowledgeId, username=username)
        return {
            "code": 0,
            "data": results
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.delete("/knowledge/delete/{knowledge_id}")
def delete_knowledge(knowledge_id: int, username: str = Depends(verify_token)):
    """
    删除知识
    """
    try:
        success = knowledge_service.delete_knowledge(knowledge_id, username=username)
        if success:
            return {
                "code": 0,
                "message": "删除成功"
            }
        else:
            raise HTTPException(status_code=404, detail="知识不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.put("/knowledge/favorite/{knowledge_id}")
def favorite_knowledge(knowledge_id: int, username: str = Depends(verify_token)):
    """
    收藏/取消收藏知识
    """
    try:
        result = knowledge_service.favorite_knowledge(knowledge_id, username=username)
        if result:
            return {
                "code": 0,
                "data": result
            }
        else:
            raise HTTPException(status_code=404, detail="知识不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

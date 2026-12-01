from fastapi import APIRouter, HTTPException, Form, Depends
from fastapi.security import HTTPBearer
from typing import List, Dict
from app.services.course_service import course_service
from app.routers.auth import verify_token

router = APIRouter()
security = HTTPBearer()

@router.get("/course/list")
def get_courses(username: str = Depends(verify_token)):
    """
    获取课程列表
    """
    try:
        courses = course_service.get_courses(username)
        return {
            "code": 0,
            "data": courses
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.post("/course/add")
def add_course(
    name: str = Form(...), 
    class_: str = Form(...), 
    time: str = Form(...), 
    location: str = Form(...), 
    progress: int = Form(...), 
    homework: bool = Form(...),
    username: str = Depends(verify_token)
):
    """
    添加课程
    """
    try:
        course_data = {
            "name": name,
            "class_": class_,
            "time": time,
            "location": location,
            "progress": progress,
            "homework": homework
        }
        course = course_service.add_course(course_data, username)
        if course:
            return {
                "code": 0,
                "data": course
            }
        else:
            raise HTTPException(status_code=500, detail="添加课程失败")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.put("/course/update")
def update_course(
    id: str = Form(...), 
    name: str = Form(...), 
    class_: str = Form(...), 
    time: str = Form(...), 
    location: str = Form(...), 
    progress: int = Form(...), 
    homework: bool = Form(...),
    username: str = Depends(verify_token)
):
    """
    更新课程
    """
    try:
        course_data = {
            "id": id,
            "name": name,
            "class_": class_,
            "time": time,
            "location": location,
            "progress": progress,
            "homework": homework
        }
        course = course_service.update_course(int(id), course_data, username)
        if course:
            return {
                "code": 0,
                "data": course
            }
        else:
            raise HTTPException(status_code=404, detail="课程不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")

@router.delete("/course/delete/{course_id}")
def delete_course(course_id: int, username: str = Depends(verify_token)):
    """
    删除课程
    """
    try:
        success = course_service.delete_course(course_id, username)
        if success:
            return {
                "code": 0,
                "message": "删除成功"
            }
        else:
            raise HTTPException(status_code=404, detail="课程不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="操作失败，请检查本机服务状态后重试")
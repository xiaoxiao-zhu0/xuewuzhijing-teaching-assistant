from datetime import datetime
from typing import Any, Dict, List

from app.database import SessionLocal
from app.models.course import Course


class CourseService:
    def get_courses(self, username: str) -> List[Dict[str, Any]]:
        """获取课程列表"""
        db = SessionLocal()
        try:
            courses = db.query(Course).filter(Course.username == username).all()
            return [
                {
                    "id": course.id,
                    "name": course.name,
                    "class": course.class_,
                    "time": course.time.isoformat() if course.time else None,
                    "location": course.location,
                    "progress": course.progress,
                    "homework": course.homework,
                }
                for course in courses
            ]
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Get courses error: %s", type(e).__name__)

            return []
        finally:
            db.close()

    def add_course(self, course_data: Dict[str, Any], username: str) -> Dict[str, Any]:
        """添加课程"""
        db = SessionLocal()
        try:
            course = Course(
                username=username,
                name=course_data.get("name"),
                class_=course_data.get("class_"),
                time=datetime.fromisoformat(course_data.get("time")),
                location=course_data.get("location"),
                progress=course_data.get("progress", 0),
                homework=course_data.get("homework", False),
            )
            db.add(course)
            db.commit()
            db.refresh(course)
            return {
                "id": course.id,
                "name": course.name,
                "class": course.class_,
                "time": course.time.isoformat() if course.time else None,
                "location": course.location,
                "progress": course.progress,
                "homework": course.homework,
            }
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Add course error: %s", type(e).__name__)

            db.rollback()
            return None
        finally:
            db.close()

    def update_course(self, course_id: int, course_data: Dict[str, Any], username: str) -> Dict[str, Any]:
        """更新课程"""
        db = SessionLocal()
        try:
            course = db.query(Course).filter(Course.id == course_id, Course.username == username).first()
            if course:
                course.name = course_data.get("name", course.name)
                course.class_ = course_data.get("class_", course.class_)
                raw_time = course_data.get("time")
                if raw_time is not None:
                    course.time = datetime.fromisoformat(raw_time)
                course.location = course_data.get("location", course.location)
                course.progress = course_data.get("progress", course.progress)
                course.homework = course_data.get("homework", course.homework)
                db.commit()
                db.refresh(course)
                return {
                    "id": course.id,
                    "name": course.name,
                    "class": course.class_,
                    "time": course.time.isoformat() if course.time else None,
                    "location": course.location,
                    "progress": course.progress,
                    "homework": course.homework,
                }
            return None
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Update course error: %s", type(e).__name__)

            db.rollback()
            return None
        finally:
            db.close()

    def delete_course(self, course_id: int, username: str) -> bool:
        """删除课程"""
        db = SessionLocal()
        try:
            course = db.query(Course).filter(Course.id == course_id, Course.username == username).first()
            if course:
                db.delete(course)
                db.commit()
                return True
            return False
        except Exception as e:
            __import__("logging").getLogger(__name__).warning("Delete course error: %s", type(e).__name__)

            db.rollback()
            return False
        finally:
            db.close()


course_service = CourseService()

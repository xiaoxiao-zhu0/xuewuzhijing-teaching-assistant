"""ORM 模型包。导入子模块以注册到共享 Base.metadata。"""

from .base import Base
from .course import Course
from .dialogue import Dialogue, DialogueMessage
from .knowledge import Knowledge
from .knowledge_chunk import KnowledgeChunk
from .upload_asset import UploadAsset
from .lesson_project import LessonProject
from .lesson_plan import LessonPlan
from .simulate_class import SimulateClass

__all__ = [
    "Base",
    "Course",
    "Dialogue",
    "DialogueMessage",
    "Knowledge",
    "LessonPlan",
    "SimulateClass",
]

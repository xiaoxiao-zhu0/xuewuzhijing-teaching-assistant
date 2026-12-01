"""教案模型。"""

from sqlalchemy import Column, Integer, String, Text

from app.models.base import Base


class LessonPlan(Base):
    """教案。"""

    __tablename__ = "lesson_plans"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    content = Column(Text)
    courseware_id = Column(String)

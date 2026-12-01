from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, String, Text
from app.models.base import Base


class LessonProject(Base):
    __tablename__ = 'lesson_projects'
    id = Column(String, primary_key=True)
    username = Column(String, nullable=False, index=True)
    payload = Column(Text, nullable=False)
    revision = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime, default=datetime.utcnow)

"""课程模型。"""

from sqlalchemy import Boolean, Column, DateTime, Integer, String

from app.models.base import Base


class Course(Base):
    """课程。"""

    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True, nullable=True)
    name = Column(String, index=True)
    class_ = Column(String)
    time = Column(DateTime)
    location = Column(String)
    progress = Column(Integer, default=0)
    homework = Column(Boolean, default=False)

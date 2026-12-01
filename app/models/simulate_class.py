"""模拟课堂记录模型。"""

from sqlalchemy import Column, Integer, String, Text

from app.models.base import Base


class SimulateClass(Base):
    """模拟课堂会话记录。"""

    __tablename__ = "simulate_classes"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True, nullable=True)
    title = Column(String, index=True)
    content = Column(Text)
    courseware_id = Column(String, nullable=True)

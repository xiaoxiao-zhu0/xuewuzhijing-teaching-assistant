"""知识库条目模型。"""

from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text

from app.models.base import Base


class Knowledge(Base):
    """知识库文件记录。title 存原始文件名，file_path 存磁盘路径。"""

    __tablename__ = "knowledge"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True, nullable=True)
    title = Column(String, index=True)
    content = Column(Text)
    file_path = Column(String)
    is_favorite = Column(Boolean, default=False)
    parse_status = Column(String, default="ready")
    parse_hint = Column(Text, default="")
    size_bytes = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

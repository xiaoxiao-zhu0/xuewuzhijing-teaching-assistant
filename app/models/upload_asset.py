from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from app.models.base import Base


class UploadAsset(Base):
    __tablename__ = "upload_assets"
    id = Column(String, primary_key=True)
    username = Column(String, nullable=False, index=True)
    storage_key = Column(String, nullable=False)
    filename = Column(String, nullable=False)
    size = Column(Integer, nullable=False)
    parsed_content = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    deletion_pending = Column(Boolean, nullable=False, default=False)

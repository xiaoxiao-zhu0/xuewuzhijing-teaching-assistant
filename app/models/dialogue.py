"""对话与会话消息模型。"""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.models.base import Base


class Dialogue(Base):
    """对话会话。"""

    __tablename__ = "dialogues"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True, nullable=True)
    session_id = Column(String, index=True)
    title = Column(String, nullable=True)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)

    messages = relationship(
        "DialogueMessage",
        back_populates="dialogue",
        cascade="all, delete-orphan",
    )


class DialogueMessage(Base):
    """单条对话消息。"""

    __tablename__ = "dialogue_messages"

    id = Column(Integer, primary_key=True, index=True)
    dialogue_id = Column(Integer, ForeignKey("dialogues.id"))
    role = Column(String)
    content = Column(Text)
    created_at = Column(DateTime)

    dialogue = relationship("Dialogue", back_populates="messages")

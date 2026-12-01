"""Searchable chunks and embeddings share the document transaction."""
from sqlalchemy import Column, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint
from app.models.base import Base


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (UniqueConstraint("knowledge_id", "chunk_index"),)
    id = Column(Integer, primary_key=True)
    knowledge_id = Column(Integer, ForeignKey("knowledge.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    location = Column(String, nullable=False)
    embedding = Column(LargeBinary, nullable=False)
    embedding_version = Column(String, nullable=False)
    content_hash = Column(String, nullable=False)

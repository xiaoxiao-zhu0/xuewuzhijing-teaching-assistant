"""Documents and retrieval live in one database; raw files remain private."""
import logging
from datetime import datetime
from pathlib import Path
import os
import uuid
from app.config import DATA_DIR, MAX_UPLOAD_BYTES
from app.database import SessionLocal
from app.models.knowledge import Knowledge
from app.models.knowledge_chunk import KnowledgeChunk
from app.services.file_parse_service import extract_text_from_file, save_upload_bytes
from app.services.retrieval_service import index_document, retrieve, clear_retrieval_cache
from app.storage import resolve_storage_path, storage_key, storage_lock

logger = logging.getLogger(__name__)


class KnowledgeService:
    @staticmethod
    def _serialize(row):
        return {"id": row.id, "filename": row.title, "favorite": bool(row.is_favorite),
                "size": row.size_bytes or 0, "status": row.parse_status or "ready",
                "hint": row.parse_hint or "", "created_at": row.created_at.isoformat() if row.created_at else None}

    def get_knowledge_list(self, username):
        with SessionLocal() as db:
            rows = db.query(Knowledge).filter_by(username=username).order_by(Knowledge.created_at.desc()).all()
            return [self._serialize(row) for row in rows]

    def upload_knowledge(self, file, username):
        raw = file.file.read(MAX_UPLOAD_BYTES + 1)
        with storage_lock:
            path = save_upload_bytes(file.filename or "upload", raw, username, "knowledge")
            try:
                content, hint = extract_text_from_file(path)
                with SessionLocal() as db:
                    row = Knowledge(username=username, title=file.filename or "upload",
                        file_path=storage_key(path), content=content, is_favorite=False,
                        size_bytes=len(raw), parse_status="ready" if content.strip() else "unparsed",
                        parse_hint=hint, created_at=datetime.utcnow())
                    db.add(row)
                    db.flush()
                    index_document(db, row)
                    db.commit()
                    return self._serialize(row)
            except Exception:
                Path(path).unlink(missing_ok=True)
                raise

    def search_knowledge(self, query, knowledge_id=None, username="", top_k=8):
        return retrieve(username, query, top_k, knowledge_id)

    def delete_knowledge(self, knowledge_id, username):
        with storage_lock, SessionLocal() as db:
            row = db.query(Knowledge).filter_by(id=knowledge_id, username=username).first()
            if row is None:
                return False
            original = resolve_storage_path(row.file_path) if row.file_path else None
            trash = DATA_DIR / ".trash" / uuid.uuid4().hex
            moved = False
            try:
                if original and original.is_file():
                    trash.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(original, trash)
                    os.utime(trash, None)
                    moved = True
                db.query(KnowledgeChunk).filter_by(knowledge_id=row.id).delete(synchronize_session=False)
                db.delete(row)
                db.commit()
            except Exception:
                db.rollback()
                if moved:
                    os.replace(trash, original)
                raise
            if moved:
                try:
                    trash.unlink()
                except OSError:
                    logger.warning("Deleted document file remains in private trash; run local cleanup")
            clear_retrieval_cache()
            return True

    def favorite_knowledge(self, knowledge_id, username):
        with SessionLocal() as db:
            row = db.query(Knowledge).filter_by(id=knowledge_id, username=username).first()
            if row is None:
                return None
            row.is_favorite = not row.is_favorite
            db.commit()
            return {"id": row.id, "favorite": bool(row.is_favorite)}


knowledge_service = KnowledgeService()

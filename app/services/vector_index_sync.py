"""Compatibility entry points: SQL chunks replace independent FAISS snapshots."""
from app.database import SessionLocal
from app.models.knowledge import Knowledge
from app.services.retrieval_service import index_document
from app.storage import storage_lock


def rebuild_vector_index_from_db():
    with storage_lock, SessionLocal() as db:
        for row in db.query(Knowledge).filter(Knowledge.username.isnot(None), Knowledge.username != "").all():
            index_document(db, row)
        db.commit()


def sync_vector_index_on_startup():
    # Reindex lazily within each authenticated owner's scope.
    return None

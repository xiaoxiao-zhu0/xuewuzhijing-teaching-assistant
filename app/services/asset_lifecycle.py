"""Durable deletion intent. Only records explicitly marked by their owner retry."""
from app.database import SessionLocal
from app.models.upload_asset import UploadAsset
from app.storage import resolve_storage_path, storage_lock
from app.services.retrieval_service import clear_retrieval_cache


def finish_delete(db, asset):
    # Intent has already committed. A lock, crash, or DB failure leaves a
    # retryable tombstone, including when the file is already gone.
    try:
        resolve_storage_path(asset.storage_key).unlink(missing_ok=True)
    except OSError:
        return False
    db.delete(asset)
    db.commit()
    clear_retrieval_cache()
    return True


def retry_pending_deletions():
    with storage_lock, SessionLocal() as db:
        for asset in db.query(UploadAsset).filter_by(deletion_pending=True).all():
            try:
                finish_delete(db, asset)
            except Exception:
                db.rollback()

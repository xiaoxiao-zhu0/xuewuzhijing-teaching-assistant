"""Deprecated: retrieval_service is the only supported retrieval boundary.

Historical FAISS snapshots are retained on disk for recovery but never loaded
or served. SQL chunks are owner-filtered before ranking and rebuilt as needed.
"""
class VectorDBService:
    def search(self, *args, **kwargs):
        raise RuntimeError("Use retrieval_service.retrieve(username, query) for authorized retrieval")


vector_db_service = VectorDBService()

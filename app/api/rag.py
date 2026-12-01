from fastapi import APIRouter, Depends, Query
from app.security import request_username
from app.services.retrieval_service import retrieve as retrieve_authorized
from app.services.embedding_service import embedding_service

router = APIRouter()


@router.post("/rag/retrieve")
def retrieve(query: str = Query(..., min_length=1, max_length=4000),
             top_k: int = Query(6, ge=1, le=20), username: str = Depends(request_username)):
    return {"code": 0, "data": {"results": retrieve_authorized(username, query, top_k),
            "retrieval_mode": "semantic_hybrid" if embedding_service.semantic else "local_lexical_hybrid"}}

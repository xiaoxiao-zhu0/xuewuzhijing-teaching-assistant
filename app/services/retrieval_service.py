"""Owner-scoped exact retrieval + BM25/RRF for a small, portable demonstration.

SQL is the source of truth. Documents, chunks and vectors commit together; no
unprotected global FAISS/JSON snapshot or remote vector service is required.
"""
from collections import Counter
from functools import lru_cache
import hashlib
import math
from threading import RLock
import numpy as np
from sqlalchemy import and_

from app.config import RAG_CHUNKER, RAG_SEMANTIC_MIN_SCORE
from app.database import SessionLocal
from app.models.knowledge import Knowledge
from app.models.knowledge_chunk import KnowledgeChunk
from app.services.embedding_service import embedding_service, tokenize
from app.services.text_chunker import chunk_records, CHUNKER_VERSION, PARAGRAPH_CHUNKER_VERSION

_index_lock = RLock()
_paragraph_chunks = RAG_CHUNKER == 'paragraph'
_chunker_version = PARAGRAPH_CHUNKER_VERSION if _paragraph_chunks else CHUNKER_VERSION


def _content_digest(content: str) -> str:
    return hashlib.sha256((_chunker_version + '\0' + content).encode()).hexdigest()


def _replace_document_index(db, document_id: int, text: str, digest: str) -> None:
    records = chunk_records(text, paragraph=_paragraph_chunks)
    embedding_texts = []
    for record in records:
        content = record['content']
        heading = record.get('heading')
        if embedding_service.semantic and heading and f'# {heading}' not in content:
            content = f'{heading}\n{content}'
        embedding_texts.append(content)
    embeddings = embedding_service.embed_texts(embedding_texts)
    db.query(KnowledgeChunk).filter_by(knowledge_id=document_id).delete(synchronize_session=False)
    for record, vector in zip(records, embeddings):
        db.add(KnowledgeChunk(knowledge_id=document_id, chunk_index=record['chunk_index'],
            content=record['content'], location=record['location'],
            embedding=np.asarray(vector, dtype='<f4').tobytes(),
            embedding_version=embedding_service.version, content_hash=digest))
    db.flush()


def index_document(db, document: Knowledge) -> None:
    if not document.username:
        return
    content = document.content or ''
    digest = _content_digest(content)
    current = (db.query(KnowledgeChunk.content_hash, KnowledgeChunk.embedding_version)
               .filter_by(knowledge_id=document.id, chunk_index=0).one_or_none())
    if current is None or (current.content_hash, current.embedding_version) != (digest, embedding_service.version):
        _replace_document_index(db, document.id, content, digest)


@lru_cache(maxsize=512)
def _term_counts(text: str) -> Counter:
    return Counter(tokenize(text))


def clear_retrieval_cache():
    _term_counts.cache_clear()


# Explicit vocabulary expansion for the demo's computing courses. These are
# lexical aliases, not semantic embeddings or model-generated query rewrites.
ALIASES = (('死锁', '相互等待', '互相等待', '都不释放资源'),
           ('LRU', '最近最少使用', '很久没用的数据'),
           ('FIFO', '先进先出'), ('缓存', 'cache'), ('二叉树', 'binary tree'))


def expand_query(query: str) -> str:
    extra = [term for group in ALIASES if any(term.casefold() in query.casefold() for term in group) for term in group]
    return query + ' ' + ' '.join(extra)


def _bm25(query: str, texts: list[str]) -> np.ndarray:
    terms = set(tokenize(query))
    counts = [_term_counts(text) for text in texts]
    lengths = np.array([sum(c.values()) for c in counts], dtype=float)
    mean = max(float(lengths.mean()), 1.0)
    scores = np.zeros(len(texts))
    for term in terms:
        frequency = sum(term in count for count in counts)
        if not frequency:
            continue
        idf = math.log(1 + (len(counts) - frequency + 0.5) / (frequency + 0.5))
        tf = np.array([count.get(term, 0) for count in counts], dtype=float)
        scores += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * lengths / mean))
    return scores


def retrieve(username: str, query: str, top_k: int = 6, knowledge_id: int | None = None,
             knowledge_ids: list[int] | None = None) -> list[dict]:
    if not username or not query.strip():
        return []
    top_k = max(1, min(int(top_k), 20))
    query = query[:2000]
    lexical_query = expand_query(query)
    scope = [Knowledge.username == username]
    if knowledge_id is not None:
        scope.append(Knowledge.id == knowledge_id)
    if knowledge_ids is not None:
        scope.append(Knowledge.id.in_(knowledge_ids))
    with _index_lock, SessionLocal() as db:
        documents = (db.query(Knowledge.id, Knowledge.content, KnowledgeChunk.content_hash,
                              KnowledgeChunk.embedding_version)
            .outerjoin(KnowledgeChunk, and_(KnowledgeChunk.knowledge_id == Knowledge.id,
                                            KnowledgeChunk.chunk_index == 0))
            .filter(*scope).all())
        if not documents:
            return []
        checked_ids = set()
        for document_id, content, indexed_digest, indexed_version in documents:
            checked_ids.add(document_id)
            content = content or ''
            digest = _content_digest(content)
            if (indexed_digest, indexed_version) != (digest, embedding_service.version):
                _replace_document_index(db, document_id, content, digest)
        rows = (db.query(KnowledgeChunk, Knowledge.title)
            .join(Knowledge, KnowledgeChunk.knowledge_id == Knowledge.id)
            .filter(*scope)
            .order_by(KnowledgeChunk.id).all())
        candidates = [{'id': c.id, 'knowledge_id': c.knowledge_id, 'chunk_index': c.chunk_index,
                       'text': c.content, 'filename': title or '', 'location': c.location,
                       'embedding': bytes(c.embedding)} for c, title in rows if c.knowledge_id in checked_ids]
        db.commit()
    if not candidates:
        return []
    texts = [f"{c['filename']}\n{c['text']}" for c in candidates]
    lexical = _bm25(lexical_query, texts)
    vector_query = query if embedding_service.semantic else lexical_query
    query_vector = np.array(embedding_service.embed_query(vector_query), dtype=np.float32)
    matrix = np.stack([np.frombuffer(c['embedding'], dtype='<f4') for c in candidates])
    dense = matrix @ query_vector
    fused = np.zeros(len(candidates))
    dense_valid = dense > RAG_SEMANTIC_MIN_SCORE if embedding_service.semantic else (dense > 0) & (lexical > 0)
    for scores, valid in [(lexical, lexical > 0), (dense, dense_valid)]:
        order = np.argsort(-scores, kind='stable')
        selected = [i for i in order if valid[i]][:50]
        for rank, index in enumerate(selected, 1):
            fused[index] += 1 / (60 + rank)
    ranking, seen = [], set()
    for i in np.argsort(-fused, kind='stable'):
        if fused[i] <= 0:
            break
        content = candidates[i]['text']
        if content not in seen:
            seen.add(content)
            ranking.append(i)
            if len(ranking) == top_k:
                break

    results = []
    for i in ranking:
        c = candidates[i]
        results.append({'id': c['knowledge_id'], 'filename': c['filename'], 'content': c['text'],
            'text': c['text'], 'score': round(float(fused[i]), 6), 'score_type': 'rrf',
            'chunk_index': c['chunk_index'],
            'citation': {'knowledge_id': c['knowledge_id'], 'chunk_index': c['chunk_index'],
                         'filename': c['filename'], 'location': c['location']}})
    return results


def _asset_scope(username, asset_ids):
    from fastapi import HTTPException
    from app.models.upload_asset import UploadAsset
    if len(asset_ids) > 10 or not all(isinstance(value, str) for value in asset_ids):
        raise HTTPException(422, '每次最多选择 10 个已上传的资料')
    return (UploadAsset.id.in_(asset_ids), UploadAsset.username == username, UploadAsset.deletion_pending == False)


def _check_assets_found(assets, asset_ids):
    if len(assets) != len(set(asset_ids)):
        from fastapi import HTTPException
        raise HTTPException(404, '上传资料不存在或无权访问')


def validate_asset_access(username: str, asset_ids: list[str]) -> None:
    if asset_ids:
        from app.models.upload_asset import UploadAsset
        with SessionLocal() as db:
            assets = db.query(UploadAsset.id).filter(*_asset_scope(username, asset_ids)).all()
            _check_assets_found(assets, asset_ids)


def retrieve_assets(username: str, asset_ids: list[str], query: str) -> list[dict]:
    if not asset_ids:
        return []
    from app.models.upload_asset import UploadAsset
    with SessionLocal() as db:
        assets = db.query(UploadAsset).filter(*_asset_scope(username, asset_ids)).all()
        _check_assets_found(assets, asset_ids)
        candidates = []
        for asset in assets:
            for record in chunk_records(asset.parsed_content or '', paragraph=_paragraph_chunks):
                candidates.append({**record, 'filename': asset.filename, 'asset_id': asset.id})
    if not candidates:
        return []
    scores = _bm25(expand_query(query), [item['content'] for item in candidates])
    results = []
    for index in np.argsort(-scores, kind='stable'):
        if scores[index] <= 0 or len(results) >= 4:
            break
        item = candidates[index]
        results.append({'content': item['content'], 'filename': item['filename'], 'citation': {
            'asset_id': item['asset_id'], 'filename': item['filename'], 'location': item['location'],
            'chunk_index': item['chunk_index']}})
    return results

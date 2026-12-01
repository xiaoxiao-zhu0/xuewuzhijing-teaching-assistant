"""Cost-free lexical baseline, or an explicitly configured local semantic model."""
from collections import Counter
import hashlib
from pathlib import Path
import re
from threading import RLock
import unicodedata
from typing import List
import numpy as np
from app.config import (
    EMBEDDING_BACKEND, EMBEDDING_DIM, EMBEDDING_MODEL_PATH, EMBEDDING_MODEL_VERSION,
    EMBEDDING_QUERY_PREFIX,
)


def tokenize(text: str) -> list[str]:
    text = unicodedata.normalize('NFKC', text or '').lower()
    terms = re.findall(r'[a-z0-9_]+', text)
    for phrase in re.findall(r'[\u4e00-\u9fff]+', text):
        if len(phrase) == 1:
            terms.append(phrase)
        for size in (2, 3):
            terms.extend(phrase[i:i+size] for i in range(len(phrase)-size+1))
    return terms


class EmbeddingService:
    def __init__(self):
        if EMBEDDING_BACKEND not in {'lexical', 'sentence-transformers'}:
            raise RuntimeError('Unsupported EMBEDDING_BACKEND')
        self._model = None
        self._lock = RLock()
        self.semantic = EMBEDDING_BACKEND == 'sentence-transformers'
        identity = str(Path(EMBEDDING_MODEL_PATH).resolve()) if self.semantic else 'ngram-v2'
        self.version = f'{EMBEDDING_BACKEND}:{hashlib.sha256(identity.encode()).hexdigest()[:12]}:{EMBEDDING_MODEL_VERSION}:{EMBEDDING_DIM}'

    def _local_model(self):
        with self._lock:
            if self._model is None:
                if not EMBEDDING_MODEL_PATH or not Path(EMBEDDING_MODEL_PATH).is_dir():
                    raise RuntimeError('请先提供本地 embedding 模型目录；不会自动下载模型')
                try:
                    from sentence_transformers import SentenceTransformer
                except ImportError:
                    raise RuntimeError('本地语义模式需要手动安装 requirements-local-models.txt') from None
                self._model = SentenceTransformer(EMBEDDING_MODEL_PATH, device='cpu', local_files_only=True, trust_remote_code=False)
            return self._model

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        if self.semantic:
            return self._local_model().encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False).tolist()
        vectors = []
        for text in texts:
            vector = np.zeros(EMBEDDING_DIM, dtype=np.float32)
            for term, count in Counter(tokenize(text)).items():
                digest = hashlib.blake2b(term.encode(), digest_size=8).digest()
                slot = int.from_bytes(digest, 'little') % EMBEDDING_DIM
                vector[slot] += (1 if digest[0] & 1 else -1) * (1 + np.log(count))
            norm = np.linalg.norm(vector)
            if norm:
                vector /= norm
            vectors.append(vector.tolist())
        return vectors

    def embed_query(self, query: str) -> List[float]:
        if self.semantic:
            query = EMBEDDING_QUERY_PREFIX + query
        return self.embed_texts([query])[0]


embedding_service = EmbeddingService()

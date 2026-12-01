"""Compare RAG modes using synthetic text or labeled questions on a course PDF."""

import argparse
from functools import cache
import json
from math import isfinite
import os
from pathlib import Path
import socket
from statistics import median
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter, sleep
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


@cache
def load_reranker(model_path):
    from sentence_transformers import CrossEncoder
    from torch.nn import Identity

    return CrossEncoder(str(model_path), device='cpu', local_files_only=True,
                        trust_remote_code=False, activation_fn=Identity())


def experiment_retrieval(retrieve, model_path, min_score):
    def retrieve_with_reranking(username, query, top_k=6, **scope):
        query = query[:2000]
        hits = retrieve(username, query, top_k=10, **scope)
        if not hits:
            return []
        pairs = [(query, f"{hit['filename']}\n{hit['content']}") for hit in hits]
        scores = load_reranker(model_path).predict(pairs)
        if scores.shape != (len(hits),):
            raise RuntimeError('Reranker must return one score per question and passage pair')
        ranked = [{**hit, 'evidence_score': float(score)} for hit, score in zip(hits, scores)
                  if isfinite(score) and (min_score is None or score >= min_score)]
        ranked.sort(key=lambda hit: hit['evidence_score'], reverse=True)
        return ranked[:max(1, min(int(top_k), 20))]

    return retrieve_with_reranking


def read_dataset(args):
    dataset = json.loads(args.dataset.read_text(encoding='utf-8'))
    if args.course_pdf:
        from app.services.file_parse_service import extract_text_from_file
        text, _ = extract_text_from_file(str(args.course_pdf))
        if not text:
            raise ValueError('Course PDF did not yield text')
        dataset['documents'] = [{'id': dataset['document_id'], 'text': text}]
    return dataset


def supports(hit, item):
    return (
        hit['filename'] == item.get('expected')
        and item['location'] in hit['citation']['location']
        and ''.join(item['evidence'].split()) in ''.join(hit['content'].split())
    )


def measure_first_chunk(questions):
    import httpx
    import uvicorn

    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        base_url = f'http://127.0.0.1:{listener.getsockname()[1]}'
        server = uvicorn.Server(uvicorn.Config('app.main:app', log_level='error'))
        thread = Thread(target=server.run, kwargs={'sockets': [listener]})
        thread.start()
        try:
            with httpx.Client(base_url=base_url, trust_env=False, timeout=60) as client:
                for _ in range(300):
                    if server.started:
                        break
                    if not thread.is_alive():
                        raise RuntimeError('Evaluation HTTP server exited during startup')
                    sleep(0.05)
                if not server.started:
                    raise RuntimeError('Evaluation HTTP server did not start')
                credentials = {
                    'username': 'evaluation', 'password': 'rag-evaluation-password',
                }
                for endpoint in ('register', 'login'):
                    response = client.post(f'/api/auth/{endpoint}', json=credentials)
                    response.raise_for_status()
                    if response.json()['code'] != 0:
                        raise RuntimeError(f'Evaluation account could not {endpoint}')
                for item in questions:
                    started = perf_counter()
                    with client.stream('POST', '/api/llm/chat_stream', json={
                        'messages': [{'role': 'user', 'content': item['query']}],
                    }) as response:
                        response.raise_for_status()
                        first_chunk_ms = None
                        completed = False
                        for line in response.iter_lines():
                            if not line.startswith('data: '):
                                continue
                            event = json.loads(line[6:])
                            if event['type'] == 'chunk' and event['content'] and first_chunk_ms is None:
                                first_chunk_ms = round((perf_counter() - started) * 1000, 2)
                            if event['type'] == 'done':
                                completed = True
                        if first_chunk_ms is None or not completed:
                            raise RuntimeError('Evaluation SSE response did not complete')
                        item['first_chunk_ms'] = first_chunk_ms
        finally:
            server.should_exit = True
            thread.join()


def summarize(results, labeled):
    positives = [item for item in results if 'expected' in item]
    unanswered = [item for item in results if 'expected' not in item]
    summary = {
        'answerable': len(positives), 'hit_at_1': sum(item['rank'] == 1 for item in positives),
        'recall_at_5': sum(bool(item['rank']) for item in positives),
        'mrr_at_5': round(sum(1 / item['rank'] for item in positives if item['rank']) / len(positives), 3)
        if positives else None,
        'unanswerable': len(unanswered), 'unanswerable_empty': sum(not item['returned'] for item in unanswered),
        'median_ms': round(median(item['latency_ms'] for item in results), 2),
    }
    if labeled:
        hits = [hit for item in results for hit in item['returned']]
        summary['returned_evidence'] = len(hits)
        unsupported = sum(not hit['supports_answer'] for hit in hits)
        summary['unsupported_evidence'] = unsupported
        summary['unsupported_evidence_rate'] = round(unsupported / len(hits), 3) if hits else None
    if 'first_chunk_ms' in results[0]:
        summary['median_first_chunk_ms'] = round(median(item['first_chunk_ms'] for item in results), 2)
    return summary


def evaluate(args):
    semantic = args.mode != 'baseline'
    with TemporaryDirectory(prefix='teaching-rag-experiment-') as temporary:
        temp = Path(temporary)
        os.environ.update(
            APP_ENV='test', APP_ENV_FILE=str(temp / 'absent.env'), APP_BASE_ENV_FILE='',
            APP_DATA_DIR=str(temp), DATABASE_URL='sqlite:///' + (temp / 'eval.db').as_posix(),
            LLM_MODE='offline', HF_HUB_OFFLINE='1', RATE_LIMIT_ENABLED='false',
            EMBEDDING_BACKEND='sentence-transformers' if semantic else 'lexical',
            EMBEDDING_MODEL_PATH=str(args.model or ''), EMBEDDING_DIM='512' if semantic else '1536',
            EMBEDDING_QUERY_PREFIX='为这个句子生成表示以用于检索相关文章：' if semantic else '',
            RAG_SEMANTIC_MIN_SCORE=str(args.min_score),
            RAG_CHUNKER='paragraph' if args.mode == 'paragraph' else 'structural',
        )
        sys.path.insert(0, str(ROOT))
        from app.database import engine, init_db, SessionLocal
        from app.models.knowledge import Knowledge
        from app.models.knowledge_chunk import KnowledgeChunk
        from app.services.retrieval_service import retrieve

        if args.reranker:
            retrieve = experiment_retrieval(retrieve, args.reranker, args.evidence_min_score)

        try:
            dataset = read_dataset(args)
            init_db()
            with SessionLocal() as db:
                db.add_all(Knowledge(username='evaluation', title=doc['id'], content=doc['text'])
                           for doc in dataset['documents'])
                db.add(Knowledge(username='other-user', title='private', content='PRIVATE_ONLY_MARKER confidential document'))
                db.commit()
            started = perf_counter()
            retrieve('evaluation', dataset['questions'][0]['query'], top_k=5)
            cold_ms = (perf_counter() - started) * 1000
            with SessionLocal() as db:
                chunks = db.query(KnowledgeChunk).count()

            results = []
            for item in dataset['questions']:
                started = perf_counter()
                hits = retrieve('evaluation', item['query'], top_k=5)
                elapsed_ms = (perf_counter() - started) * 1000
                rank = next((rank for rank, hit in enumerate(hits, 1) if supports(hit, item)), 0)
                results.append({**item, 'rank': rank, 'latency_ms': round(elapsed_ms, 2),
                                'returned': [dict(document=hit['filename'], location=hit['citation']['location'],
                                                  chunk=hit['chunk_index'], evidence_score=hit.get('evidence_score'),
                                                  supports_answer=supports(hit, item)) for hit in hits]})
            if args.http_sse:
                from app.api import llm

                with patch.object(llm, 'retrieve', retrieve):
                    measure_first_chunk(results)
            labeled = dataset.get('exhaustive_evidence_labels', False)
            splits = sorted({item['split'] for item in results if 'split' in item})
            private_hits = retrieve('evaluation', 'PRIVATE_ONLY_MARKER', top_k=5)
            return {
                'mode': args.mode, 'semantic_min_score': args.min_score if semantic else None,
                'reranker': args.reranker.name if args.reranker else None, 'evidence_min_score': args.evidence_min_score,
                'documents': len(dataset['documents']), 'chunks': chunks,
                **summarize(results, labeled), 'cold_ms': round(cold_ms, 2),
                'splits': {split: summarize([item for item in results if item['split'] == split], labeled)
                           for split in splits},
                'other_owner_excluded': all(hit['filename'] != 'private' for hit in private_hits),
                'results': results,
            }
        finally:
            engine.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('baseline', 'semantic', 'paragraph'), default='baseline')
    parser.add_argument('--model', type=Path, help='Local BAAI/bge-small-zh-v1.5 model directory')
    parser.add_argument('--min-score', type=float, default=0.15)
    parser.add_argument('--dataset', type=Path, default=ROOT / 'examples/rag-experiment.json')
    parser.add_argument('--course-pdf', type=Path)
    parser.add_argument('--reranker', type=Path)
    parser.add_argument('--evidence-min-score', type=float)
    parser.add_argument('--http-sse', action='store_true', help='Measure warm HTTP time to first offline SSE chunk')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.mode != 'baseline' and (args.model is None or not args.model.is_dir()):
        parser.error('--model must point to a local model directory for semantic modes')
    if args.reranker is not None and not args.reranker.is_dir():
        parser.error('--reranker must point to a local model directory')
    if args.evidence_min_score is not None and (args.reranker is None or not isfinite(args.evidence_min_score)):
        parser.error('--evidence-min-score must be finite and requires --reranker')
    result = evaluate(args)
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in result.items() if key != 'results'}, ensure_ascii=False))

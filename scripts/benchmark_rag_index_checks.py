"""Measure warm retrieval with synthetic documents in isolated SQLite."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import sys
import tempfile
from time import perf_counter

from sqlalchemy import event


def benchmark(document_counts, repeats):
    with tempfile.TemporaryDirectory(prefix='teaching-rag-benchmark-') as temporary:
        root = Path(temporary)
        os.environ.update(APP_ENV='test', APP_ENV_FILE=str(root / 'absent.env'), APP_BASE_ENV_FILE='',
                          APP_DATA_DIR=str(root), DATABASE_URL='sqlite:///:memory:',
                          LLM_MODE='offline', EMBEDDING_BACKEND='lexical',
                          EMBEDDING_DIM='1536', RAG_CHUNKER='structural')
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from app.database import engine, init_db, SessionLocal
        from app.models.knowledge import Knowledge
        from app.services.retrieval_service import clear_retrieval_cache, index_document, retrieve

        try:
            init_db()
            with engine.begin() as connection:
                connection.exec_driver_sql('PRAGMA temp_store=MEMORY')
            results = []
            for case, count in enumerate(document_counts):
                username = f'benchmark-{case}'
                with SessionLocal() as db:
                    documents = [Knowledge(username=username, title=f'document-{i}',
                                 content=f'LRU cache eviction removes the least recently used page. Example {i}.')
                                 for i in range(count)]
                    db.add_all(documents)
                    db.flush()
                    for document in documents:
                        index_document(db, document)
                    db.commit()

                clear_retrieval_cache()
                expected = retrieve(username, 'LRU cache eviction')
                assert len(expected) == min(count, 6)
                selects = 0

                def count_selects(_conn, _cursor, statement, _parameters, _context, _executemany):
                    nonlocal selects
                    if statement.lstrip().upper().startswith('SELECT'):
                        selects += 1

                timings, statement_counts = [], []
                event.listen(engine, 'before_cursor_execute', count_selects)
                try:
                    for _ in range(repeats):
                        selects = 0
                        start = perf_counter()
                        hits = retrieve(username, 'LRU cache eviction')
                        timings.append((perf_counter() - start) * 1000)
                        statement_counts.append(selects)
                        assert hits == expected
                finally:
                    event.remove(engine, 'before_cursor_execute', count_selects)
                results.append({'documents': count, 'selects_per_call': median(statement_counts),
                                'median_ms': round(median(timings), 2)})
            return results
        finally:
            engine.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--documents', type=int, nargs='+', default=[10, 100, 400])
    parser.add_argument('--repeats', type=int, default=7)
    args = parser.parse_args()
    if args.repeats < 1 or any(count < 1 for count in args.documents):
        parser.error('document counts and repeats must be positive')
    print(json.dumps(benchmark(args.documents, args.repeats), indent=2))

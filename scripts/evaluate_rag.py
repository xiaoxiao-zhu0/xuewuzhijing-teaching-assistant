"""Deterministic retrieval regression on synthetic documents, not a quality claim.

Uses a fresh temporary database, no server/API/model weights, no live documents.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def evaluate():
    with tempfile.TemporaryDirectory(prefix='teaching-rag-eval-') as temporary:
        root = Path(temporary)
        os.environ.update(APP_ENV='test', APP_ENV_FILE=str(root/'absent.env'), APP_DATA_DIR=str(root),
                          DATABASE_URL='sqlite:///'+(root/'database/test.db').as_posix(),
                          LLM_MODE='offline', EMBEDDING_BACKEND='lexical')
        sys.path.insert(0, str(ROOT))
        from app.database import init_db, SessionLocal, engine
        from app.models.knowledge import Knowledge
        from app.services.retrieval_service import retrieve
        init_db()
        dataset = json.loads((ROOT/'examples/rag-regression.json').read_text(encoding='utf-8'))
        try:
            with SessionLocal() as db:
                for doc in dataset['documents']:
                    db.add(Knowledge(username='evaluation', title=doc['id'], content=doc['text']))
                db.add(Knowledge(username='other-user', title='private', content='PRIVATE_ONLY_MARKER confidential document'))
                db.commit()
            outcomes = []
            for question in dataset['questions']:
                hits = retrieve('evaluation', question['query'], top_k=3)
                returned = [hit['filename'] for hit in hits]
                rank = returned.index(question['expected']) + 1 if question['expected'] in returned else 0
                outcomes.append({**question, 'returned': returned, 'rank': rank})
            count = len(outcomes)
            return {'dataset': 'synthetic retrieval regression v1', 'mode': 'lexical', 'questions': count,
                    'hit_at_1': sum(item['rank'] == 1 for item in outcomes)/count,
                    'recall_at_3': sum(item['rank'] > 0 for item in outcomes)/count,
                    'mrr_at_3': sum(1/item['rank'] for item in outcomes if item['rank'])/count,
                    'no_match_returns_empty': not retrieve('evaluation', 'ZZZ_NONEXISTENT_85912'),
                    'other_owner_returns_empty': not retrieve('evaluation', 'PRIVATE_ONLY_MARKER'),
                    'results': outcomes,
                    'scope': '仅验证小型合成数据回归；不能代表真实语料准确率或本地语义模型效果。'}
        finally:
            engine.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = evaluate()
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding='utf-8')
    print(rendered)

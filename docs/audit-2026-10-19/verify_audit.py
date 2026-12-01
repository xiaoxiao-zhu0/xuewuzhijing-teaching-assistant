"""Offline review probes: synthetic data and temporary storage only.

Does not import app.main, load .env, open live data for writing, or call a model.
"""
import ast
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent


def module(name, **values):
    item = types.ModuleType(name)
    item.__dict__.update(values)
    sys.modules[name] = item
    return item


def load_source(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


def selected(rel, names, env):
    tree = ast.parse((ROOT / rel).read_text(encoding='utf-8-sig'))
    tree.body = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names]
    exec(compile(tree, rel, 'exec'), env)
    return env


def inventory():
    env = {}
    for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            env[key.strip()] = value.strip().strip('\"\'')
    secret = os.environ.get('JWT_SECRET_KEY', env.get('JWT_SECRET_KEY', ''))
    data = {
        'jwt_secret_file_present': bool(env.get('JWT_SECRET_KEY')),
        'jwt_secret_current_process_present': bool(os.environ.get('JWT_SECRET_KEY')),
        'jwt_uses_known_default_if_current_env_loaded': not secret or secret == 'your-secret-key-change-in-production',
        'api_key_variables_present': sorted(k for k, v in env.items() if 'API_KEY' in k and v),
        'fallback_hostname': urlsplit(env.get('FALLBACK_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')).hostname,
        'pem_private_key_files': [],
        'databases': [],
    }
    for path in ROOT.glob('*.pem'):
        first = path.read_bytes()[:100]
        data['pem_private_key_files'].append({'file': path.name, 'private_key_header': b'PRIVATE KEY' in first})
    for rel in ['test.db', 'data/database/test.db']:
        path = ROOT / rel
        entry = {'file': rel, 'bytes': path.stat().st_size}
        try:
            with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
                db.execute('PRAGMA query_only=ON')
                entry['quick_check'] = db.execute('PRAGMA quick_check').fetchone()[0]
                tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
                entry['counts'] = {t: db.execute('SELECT COUNT(*) FROM "' + t.replace('"', '""') + '"').fetchone()[0] for t in tables}
                if 'knowledge' in tables:
                    cols = [r[1] for r in db.execute('PRAGMA table_info(knowledge)')]
                    if 'username' in cols:
                        entry['knowledge_without_owner'] = db.execute("SELECT COUNT(*) FROM knowledge WHERE username IS NULL OR username=''").fetchone()[0]
                if 'users' in tables and 'password_hash' in [r[1] for r in db.execute('PRAGMA table_info(users)')]:
                    entry['password_hash_lengths'] = [list(r) for r in db.execute('SELECT length(password_hash),count(*) FROM users GROUP BY length(password_hash)')]
        except Exception as exc:
            entry['error_type'] = type(exc).__name__
        data['databases'].append(entry)
    database_url = os.environ.get('DATABASE_URL', env.get('DATABASE_URL', 'sqlite:///./test.db'))
    data['configured_database_is_sqlite'] = database_url.startswith('sqlite')
    if database_url.startswith('sqlite:///'):
        configured_path = Path(database_url[len('sqlite:///'):])
        if not configured_path.is_absolute():
            configured_path = ROOT / configured_path
        data['configured_database_matches'] = [rel for rel in ['test.db', 'data/database/test.db'] if configured_path.resolve() == (ROOT / rel).resolve()]
    manifests = []
    for path in (ROOT / 'data/courseware/manifests').glob('*.json'):
        try:
            payload = json.loads(path.read_text(encoding='utf-8'))
            meta = payload.get('generation_meta') or {}
            manifests.append(bool(str(meta.get('username') or meta.get('owner') or '').strip()))
        except Exception:
            pass
    data['manifests'] = {'total': len(manifests), 'without_owner': manifests.count(False)}
    import faiss
    index_path = ROOT / 'data/knowledge_base/index/vector_index.faiss'
    meta_path = ROOT / 'data/knowledge_base/index/vector_meta.json'
    if index_path.exists() and meta_path.exists():
        import numpy as np
        try:
            index = faiss.read_index(str(index_path))
            direct_read_ok = True
        except RuntimeError:
            index = faiss.deserialize_index(np.frombuffer(index_path.read_bytes(), dtype='uint8'))
            direct_read_ok = False
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        data['persisted_vector_index'] = {'direct_read_with_current_runtime_ok': direct_read_ok, 'dimensions': index.d, 'vectors': index.ntotal, 'metadata_rows': len(meta), 'metadata_without_owner': sum(not row.get('username') for row in meta)}
    import re
    hardcoded = []
    scan_files = list((ROOT / 'app').rglob('*.py')) + list(ROOT.glob('*.py'))
    for path in scan_files:
        for i, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if re.search(r'sk-[A-Za-z0-9_-]{16,}', line):
                hardcoded.append({'file': path.relative_to(ROOT).as_posix(), 'line': i})
    data['source_api_key_literal_candidates'] = hardcoded
    for directory in ['data/uploads', 'data/courseware/interactive', 'data/knowledge_base/index', 'data/tasks', 'data/sessions']:
        files = [p for p in (ROOT / directory).rglob('*') if p.is_file()]
        data[directory] = {'files': len(files), 'bytes': sum(p.stat().st_size for p in files)}
    routes = []
    for path in sorted((ROOT / 'app/api').glob('*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8-sig'))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr in {'get', 'post', 'put', 'delete', 'patch'}:
                        text = ast.get_source_segment(path.read_text(encoding='utf-8-sig'), node)
                        routes.append({'file': path.relative_to(ROOT).as_posix(), 'line': node.lineno, 'method': dec.func.attr.upper(), 'route': ast.literal_eval(dec.args[0]), 'explicit_verify_token': 'Depends(verify_token)' in text, 'manual_identity_check': '_extract_username(' in text or '_ensure_courseware_access(' in text or 'can_access_manifest(' in text})
    data['route_inventory'] = routes
    data['python_source_syntax'] = {'files': len(list((ROOT / 'app').rglob('*.py'))), 'parse_ok': True}
    for path in (ROOT / 'app').rglob('*.py'):
        ast.parse(path.read_text(encoding='utf-8-sig'))
    return data


def probes():
    import jwt
    import numpy as np
    from typing import Any, Dict, List, Optional
    from fastapi import FastAPI, Request
    from fastapi.testclient import TestClient
    with tempfile.TemporaryDirectory(prefix='teaching-audit-') as tmp:
        base = Path(tmp)
        for folder in ['index', 'manifests', 'courseware']:
            (base / folder).mkdir()
        module('app.config', EMBEDDING_DIM=1536, KNOWLEDGE_BASE_DIR=tmp, COURSEWARE_MANIFEST_DIR=str(base/'manifests'), COURSEWARE_DIR=str(base/'courseware'), UPLOAD_DIR=str(base/'uploads'))
        emb = load_source('app.services.embedding_service', 'app/services/embedding_service.py')
        vec = load_source('app.services.vector_db_service', 'app/services/vector_db_service.py')
        store = vec.vector_db_service
        text = 'synthetic computer science private reference'
        store.add_texts([text, text], emb.embedding_service.embed_texts([text, text]), [{'knowledge_id': 1, 'username': 'synthetic_alice'}, {'knowledge_id': 2, 'username': 'synthetic_bob'}])
        rag = load_source('audit_rag', 'app/api/rag.py')
        api = FastAPI()
        api.include_router(rag.router, prefix='/api')
        with TestClient(api) as client:
            response = client.post('/api/rag/retrieve', params={'query': text, 'top_k': 8})
        owners = sorted({r['metadata']['username'] for r in response.json()['data']['results']})
        assert response.status_code == 200 and len(owners) == 2
        results = {'anonymous_rag': {'status': response.status_code, 'synthetic_owners_returned': owners}}

        scope = {'Any': Any, 'Dict': Dict, 'List': List, 'Optional': Optional, 'log_message': lambda *_: None}
        selected('app/services/fusion_service.py', {'FusionService'}, scope)
        fusion = scope['FusionService']()
        assert len(fusion._retrieve_rag_chunks({'topic': text})) == 2
        results['fusion_without_principal'] = {'synthetic_chunks_returned': 2, 'principal_argument': False}

        manifest = load_source('app.services.courseware_store', 'app/services/courseware_store.py')
        identity_scope = {'Request': Request, 'jwt': jwt, 'SECRET_KEY': 'synthetic-only', 'ALGORITHM': 'HS256'}
        selected('app/api/ppt.py', {'_extract_username'}, identity_scope)
        request = Request({'type': 'http', 'headers': [(b'x-guest-id', b'synthetic_teacher')], 'query_string': b''})
        identity = identity_scope['_extract_username'](request)
        assert manifest.can_access_manifest({'generation_meta': {'username': 'synthetic_teacher'}}, identity)
        results['guest_identity_spoof'] = {'authenticated': False, 'claimed_registered_owner_accepted': True}
        assert manifest.can_access_manifest({}, 'anyone')
        results['legacy_manifest_without_owner'] = {'anonymous_allowed': True}

        asset_scope = {'Any': Any, 'Dict': Dict, 'List': List, 'Optional': Optional, 'os': os, 'shutil': __import__('shutil'), 're': __import__('re'), 'log_message': lambda *_: None, 'COURSEWARE_DIR': str(base/'courseware'), 'load_manifest': manifest.load_manifest, 'update_manifest': manifest.update_manifest}
        selected('app/services/interactive_content_service.py', {'InteractiveContentService'}, asset_scope)
        service = asset_scope['InteractiveContentService']()
        private_file = base / 'synthetic-private.txt'
        private_file.write_text('AUDIT-SYNTHETIC-ONLY', encoding='utf-8')
        response = service.attach_existing_asset('synthetic-courseware', str(private_file), asset_type='html')
        copied = Path(response['data']['filepath'])
        assert copied.read_text(encoding='utf-8') == 'AUDIT-SYNTHETIC-ONLY'
        from fastapi.staticfiles import StaticFiles
        static_api = FastAPI()
        static_api.mount('/interactive', StaticFiles(directory=service.output_dir))
        with TestClient(static_api) as client:
            public_response = client.get('/interactive/' + copied.name)
        assert public_response.status_code == 200 and public_response.text == 'AUDIT-SYNTHETIC-ONLY'
        results['asset_copy_and_public_read'] = {'non_media_extension_copied': True, 'synthetic_public_get_status': public_response.status_code}

        chunk = load_source('audit_chunk', 'app/services/text_chunker.py')
        chunks = chunk.chunk_text('甲' * 1000)
        results['chunking'] = {'input_characters': 1000, 'chunks': len(chunks), 'tail_lengths': [len(v) for v in chunks[-6:]]}
        assert chunks and all(0 < len(value) <= 700 for value in chunks)
        query = emb.embedding_service.embed_query('如何识别并避免死锁')
        candidates = ['如何识别并避免死锁', '怎样防止多个进程互相等待资源', '今天的食堂菜单有哪些']
        results['hash_embedding_demo'] = [{'text': candidate, 'cosine': round(float(np.dot(query, emb.embedding_service.embed_query(candidate))), 4)} for candidate in candidates]
        results['embedding_demo_scope'] = 'illustrative only; not a retrieval benchmark'
        store.clear_memory_only()
        store.add_texts([text] * 8 + [text + ' additional'], emb.embedding_service.embed_texts([text] * 8 + [text + ' additional']), [{'username': 'synthetic_bob'}] * 8 + [{'username': 'synthetic_alice'}])
        hits = store.search(emb.embedding_service.embed_query(text), top_k=8)
        visible = [hit for hit in hits if hit['metadata'].get('username') == 'synthetic_alice']
        assert not visible
        results['post_filter_recall_loss'] = {'authorized_documents_in_corpus': 1, 'authorized_documents_after_global_top8_filter': len(visible)}
        parser = load_source('audit_file_parse', 'app/services/file_parse_service.py')
        long_file = base / 'synthetic-long.txt'
        long_file.write_text('甲' * 20000 + 'AUDIT-END-MARKER', encoding='utf-8')
        extracted, _ = parser.extract_text_from_file(str(long_file))
        assert 'AUDIT-END-MARKER' not in extracted
        results['document_truncation'] = {'original_characters': 20016, 'extracted_characters': len(extracted), 'end_marker_preserved': False}
        from fastapi import Depends, HTTPException, status
        from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
        auth_scope = {'Depends': Depends, 'security': HTTPBearer(), 'HTTPAuthorizationCredentials': HTTPAuthorizationCredentials, 'jwt': jwt, 'SECRET_KEY': 'synthetic-only', 'ALGORITHM': 'HS256', 'HTTPException': HTTPException, 'status': status}
        selected('app/routers/auth.py', {'verify_token'}, auth_scope)
        try:
            auth_scope['verify_token'](HTTPAuthorizationCredentials(scheme='Bearer', credentials='invalid'))
            invalid_token_error = 'none'
        except Exception as exc:
            invalid_token_error = type(exc).__name__
        assert invalid_token_error == 'AttributeError'
        results['pyjwt'] = {'version': jwt.__version__, 'JWTError_attribute_present': hasattr(jwt, 'JWTError')}
        results['invalid_token_handling'] = {'exception_type': invalid_token_error}
        return results


if __name__ == '__main__':
    payload = {'scope': '2026-10-19 local snapshot; offline synthetic probes and read-only aggregates', 'inventory': inventory(), 'probes': probes()}
    (OUT / 'evidence.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in payload.items() if k != 'inventory'}, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in payload['inventory'].items() if k != 'route_inventory'}, ensure_ascii=False, indent=2))

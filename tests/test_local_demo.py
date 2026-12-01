"""Offline integration tests with isolated SQLite, files and signed sessions."""
import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
from threading import Event
from time import monotonic, sleep
import unittest
from unittest.mock import Mock, patch
import uuid
import subprocess
import sys

_temporary = tempfile.TemporaryDirectory(prefix='teaching-tests-')
DATA = Path(_temporary.name)
os.environ.update(APP_ENV='test', APP_ENV_FILE=str(DATA/'absent.env'), APP_DATA_DIR=str(DATA),
                  DATABASE_URL='sqlite:///'+(DATA/'test.db').as_posix(),
                  LLM_MODE='offline', EMBEDDING_BACKEND='lexical', RATE_LIMIT_ENABLED='false')

from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal, engine
from app.routers.auth import User
from app.services.courseware_store import update_manifest, load_manifest
from app.services.retrieval_service import retrieve
from app.config import MAX_UPLOAD_BYTES


class LocalDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lifespan_client = TestClient(app)
        cls.lifespan_client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.lifespan_client.__exit__(None, None, None)
        engine.dispose()

    def setUp(self):
        self.no_cloud = patch('urllib.request.urlopen', side_effect=AssertionError('Unexpected external model call'))
        self.no_cloud.start()
        self.addCleanup(self.no_cloud.stop)
        self.client, self.username = self.account()
        self.other, self.other_name = self.account()

    def account(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        username = 'test_' + uuid.uuid4().hex[:10]
        self.assertEqual(client.post('/api/auth/register', json={'username': username, 'password': 'test-password-123'}).json()['code'], 0)
        result = client.post('/api/auth/login', json={'username': username, 'password': 'test-password-123'})
        self.assertEqual(result.json()['code'], 0)
        return client, username

    def document(self, client, name, content):
        response = client.post('/api/knowledge/upload', files={'file': (name, content.encode(), 'text/plain')})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()['data']['id']

    def courseware(self, username):
        course_id = uuid.uuid4().hex
        update_manifest(course_id, title='测试课件', generation_meta={'username': username},
                        ppt_outline={'slides': [{'title': '概念', 'content': ['测试资料内容']}]})
        return course_id

    def ppt_preview_fixture(self):
        from app.config import COURSEWARE_DIR
        course_id = self.courseware(self.username)
        (Path(COURSEWARE_DIR) / f'{course_id}.pptx').touch()
        return course_id, f'/api/ppt/preview/{course_id}/task'

    def wait_for_preview(self, task_id):
        deadline = monotonic() + 5
        while monotonic() < deadline:
            task = self.client.get(f'/api/task/{task_id}').json()['data']
            if task['status'] in {'completed', 'failed'}:
                return task
            sleep(0.01)
        self.fail('Preview task did not finish')

    def test_ppt_preview_queue_is_owner_scoped_and_reuses_running_task(self):
        course_id, url = self.ppt_preview_fixture()
        started, release = Event(), Event()

        def convert(_path, output):
            started.set()
            if not release.wait(5):
                raise RuntimeError('Test did not release conversion')
            for page in (10, 2, 1):
                (output / f'Slide{page}.png').write_bytes(str(page).encode())

        self.assertEqual(self.other.post(url).status_code, 403)
        with patch('app.services.ppt_preview_service.ppt_preview_service._export_raw_images', side_effect=convert):
            try:
                response = self.client.post(url)
                self.assertEqual(response.status_code, 202)
                task_id = response.json()['data']['task_id']
                self.assertTrue(started.wait(5))
                self.assertEqual(self.client.post(url).json()['data']['task_id'], task_id)
                self.assertEqual(self.other.get(f'/api/task/{task_id}').status_code, 403)
                self.assertEqual(self.client.get(f'/api/task/{task_id}').json()['data']['status'], 'running')
            finally:
                release.set()
            task = self.wait_for_preview(task_id)
        self.assertEqual(task['status'], 'completed')
        images = task['result']['images']
        self.assertEqual([self.client.get(image).content for image in images], [b'1', b'2', b'10'])
        self.assertEqual(self.other.get(images[0]).status_code, 403)
        cached = self.client.post(url)
        self.assertEqual(cached.status_code, 200)
        self.assertEqual(cached.json()['data']['images'], images)
        with patch('app.services.ppt_preview_service.ppt_preview_service._export_raw_images', side_effect=RuntimeError):
            failed_id = self.client.post(url, json={'force': True}).json()['data']['task_id']
            self.assertEqual(self.wait_for_preview(failed_id)['status'], 'failed')
        self.assertEqual(self.client.post(f'/api/ppt/preview/{course_id}').json()['data']['images'], images)

    def test_ppt_preview_task_cannot_publish_an_old_revision(self):
        course_id, url = self.ppt_preview_fixture()

        def convert(_path, output):
            update_manifest(course_id, edit_revision=1)
            (output / 'Slide1.png').touch()

        with patch('app.services.ppt_preview_service.ppt_preview_service._export_raw_images', side_effect=convert):
            task_id = self.client.post(url).json()['data']['task_id']
            task = self.wait_for_preview(task_id)
        self.assertEqual(task['status'], 'failed')
        self.assertIn('课件已更新', task['result']['message'])
        self.assertFalse(load_manifest(course_id).get('preview_images'))

    def test_rag_evidence_gate_is_experimental_and_reranks_at_most_ten_unique_candidates(self):
        import numpy as np
        from scripts import evaluate_rag_experiment

        for index in range(12):
            self.document(self.client, f'd{index:02}.txt', f'队列操作和检查位置。记录标识 {index}。')
        self.document(self.client, 'duplicate.txt', '队列操作和检查位置。记录标识 0。')
        reranker = Mock()
        reranker.predict.return_value = np.array([0.5, 0.49, 0.5, 0.9, float('nan'), *([-1] * 5)])
        experiment = evaluate_rag_experiment.experiment_retrieval(retrieve, 'mock-model', 0.5)
        with patch.object(evaluate_rag_experiment, 'load_reranker', return_value=reranker):
            regular_hits = retrieve(self.username, '队列操作', top_k=12)
            self.assertEqual(len(regular_hits), 12)
            self.assertTrue(all('evidence_score' not in hit for hit in regular_hits))
            reranker.predict.assert_not_called()
            hits = experiment(self.username, '队列操作', top_k=10)
        pairs = reranker.predict.call_args.args[0]
        self.assertEqual(len(pairs), 10)
        self.assertEqual(len({text.split('\n', 1)[1] for _, text in pairs}), 10)
        self.assertEqual([query for query, _ in pairs], ['队列操作'] * 10)
        self.assertEqual([hit['filename'] for hit in hits], [pairs[i][1].split('\n', 1)[0] for i in (3, 0, 2)])
        self.assertEqual([hit['evidence_score'] for hit in hits], [0.9, 0.5, 0.5])
        self.assertTrue(all(hit['score_type'] == 'rrf' for hit in hits))

    def test_chunk_page_labels_are_metadata_and_inline_references_stay(self):
        from app.services.text_chunker import chunk_records
        text = '开头引用 [第 4 页]。\r\n[第 1 页]\r\n[第 2 页]\r\n# 标题\r\n正文在第二页。'
        for paragraph in (False, True):
            chunks = chunk_records(text, paragraph=paragraph)
            self.assertEqual(len(chunks), 2)
            self.assertEqual(chunks[0]['content'], '开头引用 [第 4 页]。')
            self.assertEqual(chunks[1]['location'], '[第 2 页] · # 标题')
            for chunk in chunks:
                self.assertEqual(text[chunk['start_offset']:chunk['end_offset']], chunk['content'])

    def test_unapproved_api_sources_check_attachment_access_without_loading_content(self):
        from app.api import llm
        from fastapi import HTTPException
        messages = [{'role': 'user', 'content': '检查我的资料'}]
        with (patch.object(llm, 'LLM_MODE', 'api'),
              patch.object(llm, 'retrieve', side_effect=AssertionError('Unexpected knowledge lookup')),
              patch.object(llm, 'retrieve_assets', side_effect=AssertionError('Unexpected attachment lookup'))):
            self.assertEqual(llm._prepare(self.username, {}, messages), (messages, []))
            with self.assertRaises(HTTPException) as error:
                llm._prepare(self.username, {'asset_ids': ['asset-missing']}, messages)
            self.assertEqual(error.exception.status_code, 404)

    def test_registration_login_identifier_whitespace_and_exact_password(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        username = 'trim_' + uuid.uuid4().hex[:10]
        password = ' exact-password-123 '
        email = username + '@example.com'
        result = client.post('/api/auth/register', json={
            'username': ' ' + username + ' ', 'email': ' ' + email + ' ', 'password': password
        }).json()
        self.assertEqual(result['code'], 0)
        self.assertEqual(result['data']['username'], username)
        for identifier in [' ' + username + ' ', '\t' + email + '\n']:
            result = client.post('/api/auth/login', json={'username': identifier, 'password': password}).json()
            self.assertEqual(result['code'], 0)
            self.assertEqual(client.get('/api/auth/me').json()['data']['username'], username)
        for wrong_password in [password.strip(), 'wrong-password']:
            result = client.post('/api/auth/login', json={'username': username, 'password': wrong_password}).json()
            self.assertEqual(result['code'], 1)
        for _ in range(2):
            self.assertEqual(client.post('/api/auth/register', json={
                'username': 'blank_' + uuid.uuid4().hex[:10], 'email': ' ', 'password': password
            }).json()['code'], 0)

    def test_authentication_and_guest_namespace(self):
        anonymous = TestClient(app)
        self.addCleanup(anonymous.close)
        self.assertEqual(anonymous.post('/api/rag/retrieve', params={'query': '资料'}).status_code, 401)
        course = self.courseware(self.username)
        self.assertEqual(anonymous.get('/api/courseware/preview/'+course, headers={'X-Guest-Id': self.username}).status_code, 401)
        self.assertEqual(anonymous.post('/api/auth/guest').status_code, 200)
        self.assertEqual(anonymous.get('/api/knowledge/list').status_code, 403)
        self.assertEqual(anonymous.get('/api/courseware/preview/'+course, headers={'X-Guest-Id': self.username}).status_code, 403)
        self.assertEqual(self.client.get('/api/auth/me', headers={'Authorization': 'Bearer invalid'}).status_code, 401)
        orphan = uuid.uuid4().hex
        update_manifest(orphan, title='历史无归属课件', ppt_outline={'slides': []})
        self.assertEqual(self.client.get('/api/courseware/preview/'+orphan).status_code, 403)

    def test_legacy_password_migration_revocation_and_change(self):
        with SessionLocal() as db:
            user = db.query(User).filter_by(username=self.username).one()
            user.password_hash = hashlib.sha256(b'old-password').hexdigest()
            db.commit()
        response = self.client.post('/api/auth/login', json={'username': self.username, 'password': 'old-password'})
        old_token = response.json()['data']['token']
        with SessionLocal() as db:
            self.assertTrue(db.query(User).filter_by(username=self.username).one().password_hash.startswith('pbkdf2_sha256$'))
        self.assertEqual(self.client.post('/api/auth/change-password', params={'old_password': 'old-password', 'new_password': 'changed-password'}).status_code, 422)
        self.assertEqual(self.client.post('/api/auth/change-password', json={'old_password': 'old-password', 'new_password': 'changed-password'}).json()['code'], 0)
        self.assertEqual(self.client.get('/api/auth/me', headers={'Authorization': 'Bearer '+old_token}).status_code, 401)
        self.client.post('/api/auth/login', json={'username': self.username, 'password': 'changed-password'})
        self.assertEqual(self.client.post('/api/auth/logout').status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)

    def test_private_rag_filters_before_ranking_and_long_document(self):
        for index in range(9):
            self.document(self.other, f'other-{index}.txt', '标记清扫垃圾回收算法；这是他人的机密资料。')
        kid = self.document(self.client, '自己的长文.txt', ('二叉树遍历的例子。\n'*1800)+'\n标记清扫垃圾回收算法的阶段是标记可达对象，然后清扫不可达对象。TAIL-EVIDENCE')
        response = self.client.post('/api/rag/retrieve', params={'query': '标记清扫垃圾回收算法'})
        results = response.json()['data']['results']
        self.assertTrue(results)
        self.assertTrue(all(hit['id'] == kid for hit in results))
        self.assertTrue(any('TAIL-EVIDENCE' in hit['content'] for hit in results))
        self.assertTrue(all(hit['citation']['location'] for hit in results))
        self.assertEqual(self.other.delete('/api/knowledge/delete/'+str(kid)).status_code, 404)
        self.assertEqual(self.client.delete('/api/knowledge/delete/'+str(kid)).status_code, 200)
        self.assertFalse(retrieve(self.username, '标记清扫垃圾回收算法'))

    def test_uploaded_assets_cannot_copy_server_or_another_users_files(self):
        course = self.courseware(self.username)
        response = self.client.post('/api/interactive/attach', json={'courseware_id': course, 'file_path': str(DATA/'private.txt')})
        self.assertEqual(response.status_code, 422)
        uploaded = self.other.post('/api/file/parse', files={'file': ('other.html', b'<script>document.title="test"</script>', 'text/html')})
        asset = uploaded.json()['data']['asset_id']
        self.assertEqual(self.client.post('/api/interactive/attach', json={'courseware_id': course, 'asset_id': asset}).status_code, 404)
        uploaded = self.client.post('/api/file/parse', files={'file': ('fake.txt', b'PRIVATE-SYNTHETIC', 'text/plain')})
        asset = uploaded.json()['data']['asset_id']
        self.assertEqual(self.client.post('/api/interactive/attach', json={'courseware_id': course, 'asset_id': asset, 'asset_type': 'html'}).status_code, 400)
        uploaded = self.client.post('/api/file/parse', files={'file': ('own.html', b'<p>Own interactive asset</p>', 'text/html')})
        asset = uploaded.json()['data']['asset_id']
        attached = self.client.post('/api/interactive/attach', json={'courseware_id': course, 'asset_id': asset})
        self.assertEqual(attached.status_code, 200, attached.text)
        filename = attached.json()['data']['filename']
        response = self.client.get('/interactive/'+filename)
        self.assertEqual(response.status_code, 200)
        self.assertIn('sandbox allow-scripts', response.headers['content-security-policy'])
        self.assertNotIn('allow-same-origin', response.headers['content-security-policy'])
        self.assertEqual(self.other.get('/interactive/'+filename).status_code, 404)

    def test_upload_limits_invalid_archive_and_cross_origin(self):
        self.assertEqual(self.client.post('/api/file/parse', files={'file': ('bad.docx', b'not a zip', 'application/octet-stream')}).status_code, 415)
        response = self.client.post('/api/file/parse', files={'file': ('too-big.txt', b'x'*(MAX_UPLOAD_BYTES+1), 'text/plain')})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.client.post('/api/auth/guest', headers={'Origin': 'https://untrusted.invalid'}).status_code, 403)

    def test_docx_tables_preserved(self):
        from docx import Document
        doc = Document()
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = '缓存替换策略'
        table.cell(0, 1).text = 'LRU 最近最少使用'
        output = io.BytesIO()
        doc.save(output)
        response = self.client.post('/api/knowledge/upload', files={'file': ('table.docx', output.getvalue(), 'application/octet-stream')})
        self.assertEqual(response.status_code, 200, response.text)
        hits = self.client.post('/api/rag/retrieve', params={'query': 'LRU'}).json()['data']['results']
        self.assertTrue(any('最近最少使用' in hit['content'] for hit in hits))

    def test_course_and_dashboard_ownership(self):
        response = self.client.post('/api/course/add', data={'name': '私有课程', 'class_': '1班', 'time': '2026-10-19T09:00:00', 'location': 'A101', 'progress': 0, 'homework': False})
        self.assertEqual(response.status_code, 200, response.text)
        cid = response.json()['data']['id']
        self.assertEqual(self.other.get('/api/course/list').json()['data'], [])
        self.assertEqual(self.other.delete('/api/course/delete/'+str(cid)).status_code, 404)
        self.assertEqual(self.other.get('/api/dashboard/stats').json()['data']['courses'], 0)
        self.assertEqual(self.client.get('/api/dashboard/stats').json()['data']['courses'], 1)

    def test_offline_chat_stream_uses_sources_and_saves_history(self):
        self.document(self.client, '死锁笔记.txt', '死锁的四个必要条件是互斥、占有且等待、不可抢占、循环等待。')
        response = self.client.post('/api/llm/chat_stream', json={'messages': [{'role': 'user', 'content': '死锁有哪些必要条件？'}]})
        self.assertEqual(response.status_code, 200)
        events = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith('data:')]
        self.assertEqual(events[0]['mode'], 'offline')
        self.assertTrue(events[0]['sources'])
        self.assertIn('循环等待', ''.join(event.get('content', '') for event in events))
        self.assertEqual(events[-1]['type'], 'done')
        self.assertEqual(len(self.client.get('/api/dialogue/list').json()['data']), 1)
        self.assertEqual(self.other.get('/api/dialogue/list').json()['data'], [])

    def test_full_offline_teaching_generation_and_download(self):
        self.document(self.client, '冒泡排序资料.txt', '冒泡排序通过相邻元素比较与交换，使较大元素逐步移动到序列尾部。')
        fusion = self.client.post('/api/fusion/generate_instruction', json={'requirements': {'topic': '冒泡排序', 'target_audience': '大学生', 'course_duration': '20分钟'}})
        self.assertEqual(fusion.status_code, 200, fusion.text)
        instruction = fusion.json()['data']['instruction_set']
        self.assertTrue(fusion.json()['data']['generation_meta']['is_template'])
        result = self.client.post('/api/ppt/generate', json={'instruction': '冒泡排序', 'content': '20分钟入门课', 'fusion_result': instruction, 'generation_meta': {'username': self.other_name}})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()['code'], 0, result.text)
        course = result.json()['data']['courseware_id']
        self.assertEqual(load_manifest(course)['generation_meta']['username'], self.username)
        self.assertFalse(Path(load_manifest(course)['artifacts']['ppt']).is_absolute())
        self.assertEqual(self.client.get('/api/ppt/download/'+course).status_code, 200)
        self.assertEqual(self.other.get('/api/ppt/download/'+course).status_code, 403)
        lesson = self.client.post('/api/lessonplan/generate', json={'instruction': '冒泡排序', 'content': '入门教学', 'courseware_id': course})
        self.assertEqual(lesson.json()['code'], 0, lesson.text)
        game = self.client.post('/api/interactive/ppt-content', json={'topic': '冒泡排序', 'courseware_id': course})
        self.assertEqual(game.status_code, 200, game.text)
        self.assertEqual(self.client.get('/api/courseware/export/'+course).status_code, 200)
        simulation = self.client.post('/api/simulate-class', json={'courseware_id': course})
        self.assertEqual(simulation.status_code, 200, simulation.text)
        self.assertEqual(self.other.post('/api/simulate-class', json={'courseware_id': course}).status_code, 403)
        self.assertEqual(self.client.get('/ready').json()['status'], 'ready')

    def test_streaming_parser_for_local_model(self):
        import app.services.llm_service as service_module
        class Stream:
            async def __aenter__(self): return self
            async def __aexit__(self, *args): return False
            def raise_for_status(self): pass
            async def aiter_lines(self):
                yield 'data: '+json.dumps({'choices': [{'delta': {'content': '第一段'}}]})
                yield 'data: '+json.dumps({'choices': [{'delta': {'content': '第二段'}}]})
                yield 'data: [DONE]'
        class Client(Stream):
            def __init__(self, **kwargs): pass
            def stream(self, *args, **kwargs): return Stream()
        async def collect():
            return [part async for part in service_module.llm_service.stream_chat([{'role': 'user', 'content': 'test'}])]
        with patch.object(service_module, 'LLM_MODE', 'local'), patch.object(service_module.httpx, 'AsyncClient', Client):
            self.assertEqual(asyncio.run(collect()), ['第一段', '第二段'])

    def test_invalid_json_and_external_source_consent(self):
        self.assertEqual(self.client.post('/api/llm/chat', content='{broken', headers={'Content-Type': 'application/json'}).status_code, 422)
        self.document(self.client, '私有资料.txt', '秘密标识：资料只能经用户授权后发往在线模型。')
        import app.api.llm as api_module
        captured = []
        def model(messages):
            captured.append(messages)
            return 'mock online response'
        with patch.object(api_module, 'LLM_MODE', 'api'), patch.object(api_module, 'API_PROFILE', 'free'), patch.object(api_module.llm_service, 'chat', model):
            request = {'messages': [{'role': 'user', 'content': '秘密标识'}]}
            self.assertEqual(self.client.post('/api/llm/chat', json=request).status_code, 200)
            self.assertFalse(any('资料只能经' in m['content'] for m in captured[-1]))
            request['allow_external_sources'] = True
            self.client.post('/api/llm/chat', json=request)
            self.assertTrue(any('资料只能经' in m['content'] for m in captured[-1]))

    def test_model_diagnostics_are_authenticated_metadata_only(self):
        with TestClient(app) as anonymous:
            self.assertEqual(anonymous.get('/api/llm/status').status_code, 401)
        config = self.client.get('/api/llm/status').json()['data']
        self.assertEqual(config['mode'], 'offline')
        self.assertNotIn('api_key', config)
        self.assertIsInstance(config['free_api_key_configured'], bool)
        self.assertNotIn('free_api_key', config)
        self.assertIn('max_upload_bytes', config)
        with patch('app.services.local_model.inspect_local_models', return_value={
                'status': 'ready', 'models': ['qwen2.5:3b'], 'message': 'connected'}) as probe:
            response = self.client.get('/api/llm/local-models')
            self.assertEqual(response.json()['data']['status'], 'ready')
            probe.assert_called_once()

    def test_free_api_errors_are_safe_and_never_saved_as_complete(self):
        from app.services.free_api import provider_error
        import app.api.llm as api_module
        with patch.object(api_module, 'LLM_MODE', 'api'), \
             patch.object(api_module.llm_service, 'chat', side_effect=provider_error(429)), \
             patch.object(api_module, '_save') as save:
            response = self.client.post('/api/llm/chat', json={'messages': [{'role': 'user', 'content': '合成问题'}]})
            self.assertEqual(response.status_code, 503)
            self.assertIn('不会转用付费模型', response.json()['detail'])
            save.assert_not_called()

    def test_local_model_rejects_empty_response_and_stream_without_done(self):
        import app.services.llm_service as service_module
        class IncompleteStream:
            async def __aenter__(self): return self
            async def __aexit__(self, *args): return False
            def raise_for_status(self): pass
            async def aiter_lines(self):
                yield 'data: ' + json.dumps({'choices': [{'delta': {'content': '只有部分内容'}}]})
        class Client(IncompleteStream):
            def __init__(self, **kwargs): pass
            def stream(self, *args, **kwargs): return IncompleteStream()
        async def collect():
            return [part async for part in service_module.llm_service.stream_chat([{'role': 'user', 'content': '合成问题'}])]
        with patch.object(service_module, 'LLM_MODE', 'local'):
            with patch.object(service_module.llm_service, '_local_request', return_value={'choices': []}):
                with self.assertRaises(RuntimeError):
                    service_module.llm_service.chat([{'role': 'user', 'content': '合成问题'}])
            with patch.object(service_module.httpx, 'AsyncClient', Client):
                with self.assertRaises(RuntimeError):
                    asyncio.run(collect())

    def test_incomplete_model_stream_is_not_saved_as_complete_history(self):
        import app.api.llm as api_module
        async def interrupted(messages):
            yield '部分回复'
            raise RuntimeError('Stream ended early')
        with patch.object(api_module, 'LLM_MODE', 'local'), patch.object(api_module.llm_service, 'stream_chat', interrupted):
            response = self.client.post('/api/llm/chat_stream', json={'messages': [{'role': 'user', 'content': '合成问题'}]})
        events = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith('data:')]
        self.assertEqual(events[-1]['type'], 'error')
        self.assertNotIn('done', [event['type'] for event in events])
        self.assertEqual(self.client.get('/api/dialogue/list').json()['data'], [])

    def test_restart_after_portable_restore_preserves_private_retrieval(self):
        from scripts.data_tool import backup, restore
        self.document(self.client, '迁移测试.txt', '迁移测试标记 MOVE_EVIDENCE：快照恢复后仍可检索。')
        old_token = self.client.cookies.get('teaching_session')
        with tempfile.TemporaryDirectory(prefix='teaching-relocation-') as temporary:
            root = Path(temporary)
            backup(DATA, DATA/'test.db', root/'data.zip')
            restore(root/'data.zip', root/'restored')
            env = dict(os.environ, APP_DATA_DIR=str(root/'restored'),
                       DATABASE_URL='sqlite:///'+(root/'restored/database/test.db').as_posix(),
                       TEST_USERNAME=self.username, TEST_OLD_TOKEN=old_token)
            program = '''
import os
from fastapi.testclient import TestClient
from app.main import app
with TestClient(app) as client:
    assert client.get('/api/auth/me', headers={'Authorization': 'Bearer '+os.environ['TEST_OLD_TOKEN']}).status_code == 401
    assert client.post('/api/auth/login', json={'username': os.environ['TEST_USERNAME'], 'password': 'test-password-123'}).json()['code'] == 0
    hits = client.post('/api/rag/retrieve', params={'query': 'MOVE_EVIDENCE'}).json()['data']['results']
    assert hits and all('MOVE_EVIDENCE' in hit['content'] for hit in hits)
print('RESTORE_OK')
'''
            result = subprocess.run([sys.executable, '-c', program], env=env, capture_output=True, text=True, encoding='utf-8', timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('RESTORE_OK', result.stdout)

    def test_database_failure_never_becomes_an_in_memory_demo(self):
        with tempfile.TemporaryDirectory(prefix='teaching-bad-db-') as temporary:
            root = Path(temporary)
            (root/'directory-not-a-db').mkdir()
            env = dict(os.environ, APP_DATA_DIR=str(root/'data'), DATABASE_URL='sqlite:///'+(root/'directory-not-a-db').as_posix())
            result = subprocess.run([sys.executable, '-c', 'from app.database import init_db; init_db()'],
                                    env=env, capture_output=True, text=True, encoding='utf-8', timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('已停止启动以保护持久化数据', result.stderr)

    def test_failed_dialogue_commit_never_reports_stream_complete(self):
        with patch.object(type(SessionLocal()), 'commit', side_effect=RuntimeError('synthetic disk failure')):
            response = self.client.post('/api/llm/chat_stream', json={'messages': [{'role': 'user', 'content': '测试保存失败'}]})
        events = [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith('data:')]
        self.assertEqual(events[-1]['type'], 'error')
        self.assertFalse(any(event['type'] == 'done' for event in events))

    def test_long_attachment_retrieves_full_text_and_fusion_checks_owner(self):
        text = ('二叉树遍历的课程资料。\n'*1000) + '\n附件尾部标记 ATTACHMENT_TAIL：标记清扫回收不可达对象。'
        response = self.client.post('/api/file/parse', files={'file': ('long.txt', text.encode(), 'text/plain')})
        asset = response.json()['data']
        self.assertTrue(asset['preview_only'])
        self.assertLessEqual(len(asset['content']), 3000)
        response = self.client.post('/api/llm/chat', json={'messages': [{'role': 'user', 'content': 'ATTACHMENT_TAIL'}], 'asset_ids': [asset['asset_id']]})
        self.assertIn('ATTACHMENT_TAIL', response.json()['data']['response'])
        request = {'requirements': {'topic': 'ATTACHMENT_TAIL'}, 'asset_ids': [asset['asset_id']]}
        self.assertEqual(self.other.post('/api/fusion/generate_instruction', json=request).status_code, 404)
        response = self.client.post('/api/fusion/generate_instruction', json=request)
        self.assertIn('ATTACHMENT_TAIL', response.text)

    def test_exported_quiz_escapes_model_supplied_script_markup(self):
        from html.parser import HTMLParser
        from app.services.interactive_content_service import interactive_service
        malicious = '</script><script>fetch("https://untrusted.invalid")</script>'
        html = interactive_service._create_quiz_game_html({'title': malicious, 'description': malicious,
            'items': [{'question': malicious, 'answer': 'A', 'options': ['A', 'B']}], 'feedback': {'correct': malicious}})
        class Scripts(HTMLParser):
            def __init__(self): super().__init__(); self.count = 0
            def handle_starttag(self, tag, attrs): self.count += tag == 'script'
        parser = Scripts()
        parser.feed(html)
        self.assertEqual(parser.count, 1)
        self.assertNotIn(malicious, html)


    def test_structural_citations_offsets_and_lazy_chunk_migration(self):
        from app.services.text_chunker import chunk_records
        from app.models.knowledge_chunk import KnowledgeChunk
        sample = '[第 1 页]\n# 定义\n重复段落。\n[第 2 页]\n# 例子\n重复段落。'
        records = chunk_records(sample)
        for row in records:
            self.assertEqual(sample[row['start_offset']:row['end_offset']], row['content'])
            self.assertFalse('[第 1 页]' in row['content'] and '[第 2 页]' in row['content'])
            if '例子' in row['content']:
                self.assertIn('[第 2 页]', row['location'])
        kid = self.document(self.client, '分页.txt', sample)
        with SessionLocal() as db:
            db.query(KnowledgeChunk).filter_by(knowledge_id=kid).update({'content_hash': 'legacy'})
            db.commit()
        hits = retrieve(self.username, '重复段落', knowledge_id=kid)
        self.assertTrue(hits)
        with SessionLocal() as db:
            self.assertNotEqual(db.query(KnowledgeChunk).filter_by(knowledge_id=kid).first().content_hash, 'legacy')

    def test_followup_scope_alias_and_warm_term_cache(self):
        from app.services.retrieval_service import _term_counts, clear_retrieval_cache
        from app.api.llm import _prepare
        kid = self.document(self.client, '缓存.txt', 'LRU缓存淘汰最近最少使用的页面。其缺点是维护访问顺序的开销。')
        other = self.document(self.client, '进程.txt', '死锁发生时，多个进程相互等待，都不释放资源。')
        foreign = self.document(self.other, '私有.txt', 'LRU缓存私密段落')
        messages = [{'role': 'user', 'content': '解释LRU缓存淘汰算法'}, {'role': 'assistant', 'content': '无关回答'}, {'role': 'user', 'content': '那它有哪些缺点？'}]
        _, hits = _prepare(self.username, {'knowledge_ids': [kid]}, messages)
        self.assertTrue(hits)
        self.assertTrue(all(h['id'] == kid for h in hits))
        self.assertFalse(retrieve(self.username, 'LRU', knowledge_ids=[]))
        self.assertFalse(retrieve(self.username, 'LRU', knowledge_ids=[foreign]))
        self.assertTrue(retrieve(self.username, '都不释放资源', knowledge_ids=[other]))
        clear_retrieval_cache()
        retrieve(self.username, 'LRU', knowledge_ids=[kid])
        before = _term_counts.cache_info()
        retrieve(self.username, 'LRU', knowledge_ids=[kid])
        after = _term_counts.cache_info()
        self.assertEqual(before.misses, after.misses)
        self.assertGreater(after.hits, before.hits)
        with patch('app.api.llm.retrieve', return_value=[]) as lookup:
            _prepare(self.username, {}, messages + [{'role': 'user', 'content': '那二叉树有哪些特点？'}])
        self.assertNotIn('LRU', lookup.call_args.args[1])

    def test_retrieval_checks_indexes_in_bulk_and_rebuilds_only_in_scope(self):
        from sqlalchemy import event
        from app.models.knowledge_chunk import KnowledgeChunk
        from app.services import retrieval_service

        current = self.document(self.client, '页面.txt', 'LRU cache eviction for pages.')
        stale = self.document(self.client, '缓存.txt', 'LRU cache eviction for items.')
        missing = self.document(self.client, '例子.txt', 'LRU cache eviction example.')
        foreign = self.document(self.other, '私有.txt', 'LRU cache eviction private note.')
        with SessionLocal() as db:
            db.query(KnowledgeChunk).filter(KnowledgeChunk.knowledge_id.in_([stale, foreign])).update(
                {'embedding_version': 'legacy'}, synchronize_session=False)
            db.query(KnowledgeChunk).filter_by(knowledge_id=missing).delete()
            db.commit()

        with patch.object(retrieval_service, '_replace_document_index',
                          wraps=retrieval_service._replace_document_index) as rebuild:
            hits = retrieve(self.username, 'LRU cache eviction', knowledge_ids=[current, stale, missing, foreign])
            self.assertEqual({hit['id'] for hit in hits}, {current, stale, missing})
            self.assertCountEqual([call.args[1] for call in rebuild.call_args_list], [stale, missing])

        with SessionLocal() as db:
            foreign_chunk = db.query(KnowledgeChunk).filter_by(knowledge_id=foreign, chunk_index=0).one()
            self.assertEqual(foreign_chunk.embedding_version, 'legacy')

        statements = []

        def capture_statement(_conn, _cursor, statement, _parameters, _context, _executemany):
            statements.append(statement.lstrip().split(maxsplit=1)[0].upper())

        event.listen(engine, 'before_cursor_execute', capture_statement)
        try:
            self.assertEqual(retrieve(self.username, 'LRU cache eviction'), hits)
        finally:
            event.remove(engine, 'before_cursor_execute', capture_statement)
        self.assertEqual(statements, ['SELECT', 'SELECT'])

    def test_model_failures_are_truthful_templates_and_invalid_json_raises(self):
        from app.services.fusion_service import fusion_service
        from app.services.llm_service import llm_service
        for outcome in [RuntimeError('synthetic timeout'), {'choices': [{'message': {'content': 'not JSON'}}]}, {'choices': [{'message': {'content': '{}'}}]}]:
            kwargs = {'side_effect': outcome} if isinstance(outcome, Exception) else {'return_value': outcome}
            with patch('app.services.fusion_service.LLM_MODE', 'local'), patch('app.services.llm_service.LLM_MODE', 'local'), patch.object(llm_service, '_local_request', **kwargs):
                result = fusion_service.fusion_to_instruction_set({'topic': '缓存'}, username=self.username)
                self.assertTrue(result['generation_meta']['is_template'])
                self.assertEqual(result['generation_meta']['generation_status'], 'template_fallback')
                with self.assertRaises(RuntimeError):
                    llm_service.generate_json('synthetic')
        with patch('app.services.llm_service.LLM_MODE', 'api'), patch.object(llm_service, '_qwen_generate_json', return_value={}), patch('app.services.llm_service.ALLOW_EXTERNAL_FALLBACK', False):
            with self.assertRaises(RuntimeError): llm_service.generate_json('synthetic')
        from app.services.generation_provenance import proof, verified_meta
        meta = {'mode': 'local', 'is_template': False, 'generation_status': 'model'}
        data = {'ppt_structure': {'content_pages': [{'title': '缓存', 'content': ['要点']}]}}
        meta['generation_proof'] = proof(data, meta, self.username)
        with patch('app.services.generation_provenance.LLM_MODE', 'local'):
            self.assertFalse(verified_meta(data, meta, self.username)['is_template'])
            self.assertTrue(verified_meta({'changed': True}, meta, self.username)['is_template'])
            self.assertTrue(verified_meta(data, meta, self.other_name)['is_template'])

    def test_locked_attachment_is_retriable_and_never_retrievable(self):
        from app.models.upload_asset import UploadAsset
        from app.services.asset_lifecycle import retry_pending_deletions
        response = self.client.post('/api/file/parse', files={'file': ('delete.txt', b'DELETE_EVIDENCE', 'text/plain')})
        identity = response.json()['data']['asset_id']
        self.assertEqual(self.other.delete('/api/file/assets/'+identity).status_code, 404)
        with patch.object(Path, 'unlink', side_effect=PermissionError('synthetic locked file')):
            result = self.client.delete('/api/file/assets/'+identity)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()['data']['status'], 'deletion_pending')
        self.assertEqual(self.client.get('/api/file/assets/'+identity).status_code, 404)
        with SessionLocal() as db:
            row = db.get(UploadAsset, identity)
            self.assertTrue(row.deletion_pending)
            path = DATA / row.storage_key
        self.assertTrue(path.exists())
        self.assertEqual(self.client.post('/api/llm/chat', json={'messages': [{'role': 'user', 'content': 'DELETE_EVIDENCE'}], 'asset_ids': [identity]}).status_code, 404)
        retry_pending_deletions()
        self.assertFalse(path.exists())
        with SessionLocal() as db: self.assertIsNone(db.get(UploadAsset, identity))

    def test_valid_mocked_model_and_template_fallback_labels_survive_saved_ppt(self):
        from app.services.fusion_service import fusion_service
        from app.services.llm_service import llm_service
        instruction = fusion_service._default_instruction_set({'topic': '测试课程'}, [], [])
        valid = {'choices': [{'message': {'content': json.dumps({'instruction_set': instruction}, ensure_ascii=False)}}]}
        with patch('app.services.fusion_service.LLM_MODE', 'local'), patch('app.services.llm_service.LLM_MODE', 'local'), patch('app.services.generation_provenance.LLM_MODE', 'local'):
            for mocked, expected in [(valid, False), (RuntimeError('synthetic unavailable'), True)]:
                kwargs = {'side_effect': mocked} if isinstance(mocked, Exception) else {'return_value': mocked}
                with patch.object(llm_service, '_local_request', **kwargs):
                    bundle = self.client.post('/api/fusion/generate_instruction', json={'requirements': {'topic': '测试课程'}}).json()['data']
                self.assertEqual(bundle['generation_meta']['is_template'], expected)
                result = self.client.post('/api/ppt/generate', json={'instruction': '测试课程', 'content': '测试', 'fusion_result': bundle['instruction_set'], 'generation_meta': bundle['generation_meta']})
                self.assertEqual(result.json()['code'], 0, result.text)
                saved = load_manifest(result.json()['data']['courseware_id'])
                self.assertEqual(saved['generation_meta']['is_template'], expected)
                self.assertEqual(saved['generation_meta']['mode'], 'local')

    def test_attachment_db_commit_failure_retains_restart_tombstone(self):
        from app.models.upload_asset import UploadAsset
        from app.services.asset_lifecycle import finish_delete, retry_pending_deletions
        identity = self.client.post('/api/file/parse', files={'file': ('commit.txt', b'commit evidence', 'text/plain')}).json()['data']['asset_id']
        with SessionLocal() as db:
            row = db.get(UploadAsset, identity); row.deletion_pending = True; db.commit()
            with patch.object(db, 'commit', side_effect=RuntimeError('synthetic db failure')):
                with self.assertRaises(RuntimeError): finish_delete(db, row)
            db.rollback()
        with SessionLocal() as db: self.assertTrue(db.get(UploadAsset, identity).deletion_pending)
        retry_pending_deletions()
        with SessionLocal() as db: self.assertIsNone(db.get(UploadAsset, identity))

    def test_slide_edit_versions_conflict_rollback_and_owned_export(self):
        identity = self.courseware(self.username)
        original = [{'type': 'title', 'title': '原始标题', 'content': ['封面'], 'notes': '原始备注'}, {'type': 'content', 'title': '第二页', 'content': ['内容一', '内容二'], 'notes': '教师备注'}]
        update_manifest(identity, ppt_outline={'title': '原始标题', 'slides': original})
        body = {'expected_revision': 0, 'slide_index': 1, 'title': '已修改', 'content': ['新内容'], 'notes': '新备注'}
        self.assertEqual(self.other.put(f'/api/courseware/{identity}/slide', json=body).status_code, 403)
        result = self.client.put(f'/api/courseware/{identity}/slide', json=body)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()['data']['ppt_outline']['slides'][0], original[0])
        self.assertEqual(result.json()['data']['edit_revision'], 1)
        self.assertEqual(self.client.put(f'/api/courseware/{identity}/slide', json=body).status_code, 409)
        self.assertEqual(self.client.get(f'/api/ppt/download/{identity}').status_code, 200)
        self.assertEqual(self.client.get(f'/api/courseware/export/{identity}').status_code, 200)
        self.assertEqual(self.other.post(f'/api/courseware/{identity}/restore', json={'expected_revision': 1, 'revision': 0}).status_code, 403)
        restored = self.client.post(f'/api/courseware/{identity}/restore', json={'expected_revision': 1, 'revision': 0})
        self.assertEqual(restored.json()['data']['ppt_outline']['slides'], original)
        self.assertEqual(restored.json()['data']['edit_revision'], 2)
        self.assertEqual(len(self.client.get(f'/api/courseware/{identity}/versions').json()['data']['versions']), 2)
        before = load_manifest(identity)
        with patch('app.services.courseware_editor.save_manifest', side_effect=OSError('synthetic atomic replace failure')):
            from app.services.courseware_editor import edit_slide
            with self.assertRaises(OSError): edit_slide(identity, self.username, 2, 0, 'bad', ['bad'], '')
        self.assertEqual(load_manifest(identity), before)

    def test_preparation_projects_scope_sources_resume_and_optimistic_update(self):
        from app.models.knowledge import Knowledge
        kid = self.document(self.client, '资料.txt', 'LRU缓存淘汰')
        foreign = self.document(self.other, '不属于我.txt', '私密')
        body = {'topic': '缓存课程', 'target_audience': '大二学生', 'course_duration': '20分钟', 'teaching_objectives': ['比较LRU与FIFO'], 'knowledge_ids': [kid]}
        result = self.client.post('/api/projects', json=body)
        self.assertEqual(result.status_code, 200, result.text)
        project = result.json()['data']; identity = project['id']
        self.assertEqual(self.other.get('/api/projects/'+identity).status_code, 404)
        self.assertEqual(self.other.put('/api/projects/'+identity, json=body).status_code, 404)
        self.assertEqual(self.client.post('/api/projects', json={**body, 'knowledge_ids': [foreign]}).status_code, 404)
        course = self.courseware(self.username)
        update = {**body, 'expected_revision': 0, 'current_courseware_id': course}
        self.assertEqual(self.client.put('/api/projects/'+identity, json=update).status_code, 200)
        self.assertEqual(self.client.put('/api/projects/'+identity, json=update).status_code, 409)
        with SessionLocal() as db:
            db.query(Knowledge).filter_by(id=kid).update({'content': '资料发生修改'}); db.commit()
        result = self.client.get('/api/projects/'+identity).json()['data']
        self.assertTrue(result['sources_changed'])
        self.assertEqual(result['current_courseware_id'], course)

    def test_browser_cookie_bearer_identity_mismatch_is_rejected(self):
        token = self.other.cookies.get('teaching_session')
        result = self.client.get('/api/auth/me', headers={'Authorization': 'Bearer '+token})
        self.assertEqual(result.status_code, 409)

    def test_courseware_deletion_is_owner_scoped_durable_and_does_not_delete_uploads(self):
        from app.services.courseware_lifecycle import retry_pending_courseware
        identity = self.courseware(self.username)
        ppt = DATA/'courseware'/f'{identity}.pptx'; ppt.write_bytes(b'synthetic ppt')
        unrelated = DATA/'courseware'/f'{identity}_other.pptx'; unrelated.write_bytes(b'keep')
        source = self.client.post('/api/file/parse', files={'file': ('keep.txt', b'keep source', 'text/plain')}).json()['data']['asset_id']
        self.assertEqual(self.other.delete('/api/courseware/'+identity).status_code, 404)
        with patch.object(Path, 'unlink', side_effect=PermissionError('synthetic lock')):
            result = self.client.delete('/api/courseware/'+identity)
        self.assertEqual(result.json()['data']['status'], 'deletion_pending')
        self.assertEqual(self.client.get('/api/courseware/preview/'+identity).status_code, 403)
        self.assertTrue(any(row['status'] == 'deletion_pending' for row in self.client.get('/api/courseware').json()['data']))
        retry_pending_courseware()
        self.assertFalse(ppt.exists())
        self.assertTrue(unrelated.exists())
        self.assertEqual(self.client.get('/api/file/assets/'+source).status_code, 200)

    def test_storage_counts_revisions_and_blocks_low_global_capacity(self):
        from app.services.storage_budget import storage_usage, assert_storage_available
        identity = self.courseware(self.username)
        before = storage_usage(self.username)['user_bytes']
        path = DATA/'courseware/revisions'/identity/'synthetic.pptx'
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(b'x'*4096)
        self.assertGreaterEqual(storage_usage(self.username)['user_bytes'], before+4096)
        with patch('app.services.storage_budget.MAX_TOTAL_STORAGE_BYTES', 1):
            from fastapi import HTTPException
            with self.assertRaises(HTTPException) as error: assert_storage_available(self.username, 100)
        self.assertEqual(error.exception.status_code, 507)


if __name__ == '__main__':
    unittest.main()

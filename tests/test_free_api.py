"""Synthetic credentials and MockTransport only; never consumes provider quota."""
import asyncio
import json
import unittest
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import httpx
from app.services.free_api import FreeAPIError, FreeAPISettings


class FreeAPITests(unittest.TestCase):
    def test_private_file_overlays_credentials_without_changing_signing_key(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            signing_key = 'synthetic-signing-key-for-overlay-test-123456'
            (root/'base.env').write_text('JWT_SECRET_KEY=' + signing_key + '\nFREE_API_PROVIDER=modelscope\n', encoding='utf-8')
            (root/'private.env').write_text('FREE_API_KEY=synthetic-private-key\nFREE_API_PROVIDER=openrouter\n', encoding='utf-8')
            env = {name: value for name, value in os.environ.items()
                   if name not in {'JWT_SECRET_KEY', 'FREE_API_KEY', 'FREE_API_PROVIDER', 'FREE_API_MODEL'}}
            env.update(APP_BASE_ENV_FILE=str(root/'base.env'), APP_ENV_FILE=str(root/'private.env'),
                       APP_DATA_DIR=str(root/'data'), DATABASE_URL='sqlite:///:memory:', LLM_MODE='offline')
            code = ('from app.config import JWT_SECRET_KEY, FREE_API_KEY, FREE_API_PROVIDER, FREE_API_MODEL; '
                    f'assert JWT_SECRET_KEY == {signing_key!r}; '
                    'assert FREE_API_KEY == "synthetic-private-key"; '
                    'assert FREE_API_PROVIDER == "openrouter"; assert FREE_API_MODEL == "openrouter/free"')
            result = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_fixed_endpoints_and_free_only_model_names(self):
        settings = FreeAPISettings('openrouter', 'openrouter/free', 'synthetic-secret').validate()
        self.assertEqual(settings.base_url, 'https://openrouter.ai/api/v1')
        self.assertNotIn('synthetic-secret', repr(settings))
        self.assertEqual(settings.extras()['provider']['max_price'], {'prompt': 0, 'completion': 0})
        FreeAPISettings('openrouter', 'vendor/model:free', 'synthetic').validate()
        for provider, model, key in [('openrouter', 'vendor/paid', 'key'), ('modelscope', 'bad\nmodel', 'key'),
                                     ('other', 'model', 'key'), ('modelscope', 'Qwen/Qwen3-8B', '')]:
            with self.subTest(provider=provider, model=model), self.assertRaises(FreeAPIError):
                FreeAPISettings(provider, model, key).validate()

    def run_request(self, handler, action, provider='modelscope', model='Qwen/Qwen3-8B', key='synthetic-secret'):
        import app.services.llm_service as module
        real_client = httpx.Client
        def client(**kwargs):
            self.assertFalse(kwargs['trust_env'])
            self.assertFalse(kwargs['follow_redirects'])
            return real_client(transport=httpx.MockTransport(handler), **kwargs)
        with patch.multiple(module, LLM_MODE='api', API_PROFILE='free', FREE_API_PROVIDER=provider,
                            FREE_API_MODEL=model, FREE_API_KEY=key), \
             patch.object(module.httpx, 'Client', side_effect=client), \
             patch.object(module.llm_service, '_qwen_chat', side_effect=AssertionError('Paid route')), \
             patch.object(module.llm_service, '_fallback_chat', side_effect=AssertionError('Fallback route')), \
             patch.object(module.llm_service, '_qwen_generate_json', side_effect=AssertionError('Paid JSON route')), \
             patch.object(module.llm_service, '_fallback_generate_json', side_effect=AssertionError('Fallback JSON route')):
            return action(module.llm_service)

    def test_chat_and_json_use_official_endpoint_and_bearer(self):
        seen = []
        def handler(request):
            payload = json.loads(request.content)
            seen.append(payload)
            self.assertEqual(str(request.url), 'https://api-inference.modelscope.cn/v1/chat/completions')
            self.assertEqual(request.headers['authorization'], 'Bearer synthetic-secret')
            self.assertEqual(payload['model'], 'Qwen/Qwen3-8B')
            content = '{"topic":"合成课程"}' if payload.get('response_format') else '合成回复'
            return httpx.Response(200, json={'choices': [{'message': {'content': content}, 'finish_reason': 'stop'}]})
        self.assertEqual(self.run_request(handler, lambda service: service.chat([{'role': 'user', 'content': '合成问题'}])), '合成回复')
        self.assertEqual(self.run_request(handler, lambda service: service.generate_json('合成 JSON 请求')), {'topic': '合成课程'})
        self.assertFalse(seen[0]['enable_thinking'])
        self.assertEqual(seen[1]['response_format'], {'type': 'json_object'})

    def test_quota_errors_stop_without_paid_fallback_or_secret(self):
        for status in (401, 402, 429, 500):
            requests = []
            def handler(request):
                requests.append(request)
                return httpx.Response(status, text='provider body synthetic-secret')
            with self.subTest(status=status), self.assertRaises(FreeAPIError) as error:
                self.run_request(handler, lambda service: service.chat([{'role': 'user', 'content': 'test'}]))
            self.assertEqual(len(requests), 1)
            self.assertNotIn('synthetic-secret', str(error.exception))
            self.assertNotIn('provider body', str(error.exception))

    def test_missing_key_makes_no_connection(self):
        def handler(request):
            self.fail('Missing key must not connect')
        with self.assertRaises(FreeAPIError):
            self.run_request(handler, lambda service: service.generate_json('test'), key='')

    def test_invalid_or_truncated_json_never_becomes_template_success(self):
        for response in ({'choices': [{'message': {'content': 'not json'}, 'finish_reason': 'stop'}]},
                         {'choices': [{'message': {'content': '{"topic":"x"}'}, 'finish_reason': 'length'}]}):
            with self.subTest(response=response), self.assertRaises(FreeAPIError):
                self.run_request(lambda request: httpx.Response(200, json=response), lambda service: service.generate_json('test'))

    def test_stream_uses_free_payload_and_requires_done(self):
        import app.services.llm_service as module
        real_client = httpx.AsyncClient
        seen = []
        body = 'data: ' + json.dumps({'choices': [{'delta': {'content': '合成流式回复'}}]}) + '\n\ndata: [DONE]\n\n'
        status = 200
        def handler(request):
            seen.append(json.loads(request.content))
            self.assertEqual(str(request.url), 'https://openrouter.ai/api/v1/chat/completions')
            return httpx.Response(status, text=body)
        def client(**kwargs):
            return real_client(transport=httpx.MockTransport(handler), **kwargs)
        async def collect():
            return [part async for part in module.llm_service.stream_chat([{'role': 'user', 'content': '合成问题'}])]
        with patch.multiple(module, LLM_MODE='api', API_PROFILE='free', FREE_API_PROVIDER='openrouter',
                            FREE_API_MODEL='openrouter/free', FREE_API_KEY='synthetic-secret'), \
             patch.object(module.httpx, 'AsyncClient', side_effect=client):
            self.assertEqual(asyncio.run(collect()), ['合成流式回复'])
            self.assertEqual(seen[-1]['provider']['max_price'], {'prompt': 0, 'completion': 0})
            self.assertNotIn('models', seen[-1])
            body = body.replace('data: [DONE]\n\n', '')
            with self.assertRaises(RuntimeError):
                asyncio.run(collect())
            status = 429
            with self.assertRaises(FreeAPIError) as error:
                asyncio.run(collect())
            self.assertIn('不会转用付费模型', str(error.exception))

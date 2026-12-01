"""Compatibility metadata checks never send teaching data or load models."""
import unittest
from unittest.mock import patch

import httpx
from app.services.local_model import inspect_local_models, validate_local_endpoint, validate_local_model


class LocalModelTests(unittest.TestCase):
    def test_only_loopback_v1_endpoints_are_accepted(self):
        for base in ('http://127.0.0.1:11434/v1/', 'http://localhost:1234/v1', 'http://[::1]:11434/v1'):
            self.assertEqual(validate_local_endpoint(base), base.rstrip('/'))
        for base in ('https://example.com/v1', 'http://localhost.example.com/v1',
                     'http://user:secret@localhost:11434/v1', 'file:///v1',
                     'http://127.0.0.1:bad/v1', 'http://[::1',
                     'http://localhost/v1?forward=remote', 'http://localhost/v1#x',
                     'http://localhost/admin', 'http://local\nhost/v1'):
            with self.subTest(base=base), self.assertRaises(ValueError):
                validate_local_endpoint(base)

    def test_cloud_model_aliases_are_rejected(self):
        self.assertEqual(validate_local_model('qwen2.5:3b'), 'qwen2.5:3b')
        for model in ('qwen3:4b-cloud', 'cloud/model', 'qwen3:cloud', '', 'bad\nmodel'):
            with self.subTest(model=model), self.assertRaises(ValueError):
                validate_local_model(model)

    def inspect(self, handler):
        actual_client = httpx.Client
        def client(**kwargs):
            self.assertFalse(kwargs['trust_env'])
            self.assertFalse(kwargs['follow_redirects'])
            return actual_client(transport=httpx.MockTransport(handler), **kwargs)
        with patch('app.services.local_model.httpx.Client', side_effect=client):
            return inspect_local_models('http://127.0.0.1:11434/v1', 'qwen2.5:3b')

    def test_metadata_only_get_and_no_cloud_aliases(self):
        seen = []
        def handler(request):
            seen.append((request.method, str(request.url), request.content))
            return httpx.Response(200, json={'data': [{'id': 'qwen2.5:3b'}, {'id': 'qwen3:4b-cloud'}, {'id': 'qwen2.5:3b'}]})
        result = self.inspect(handler)
        self.assertEqual(result['status'], 'ready')
        self.assertEqual(result['models'], ['qwen2.5:3b'])
        self.assertEqual(seen, [('GET', 'http://127.0.0.1:11434/v1/models', b'')])

    def test_unavailable_redirect_invalid_payload_and_missing_model(self):
        cases = [
            (lambda req: httpx.Response(302, headers={'location': 'https://remote.invalid/v1/models'}), 'unavailable'),
            (lambda req: httpx.Response(200, json={'data': []}), 'model_missing'),
            (lambda req: httpx.Response(200, text='not json'), 'unavailable'),
            (lambda req: httpx.Response(200, json={'data': None}), 'unavailable'),
        ]
        for handler, status in cases:
            with self.subTest(status=status):
                self.assertEqual(self.inspect(handler)['status'], status)

    def test_invalid_config_never_connects(self):
        with patch('app.services.local_model.httpx.Client') as client:
            self.assertEqual(inspect_local_models('https://remote.invalid/v1', 'qwen2.5:3b')['status'], 'invalid_config')
            client.assert_not_called()

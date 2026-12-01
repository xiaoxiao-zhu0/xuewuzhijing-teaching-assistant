"""Small single-process guardrails for demos, not a distributed rate limiter."""
from collections import defaultdict, deque
import os
import time
from starlette.responses import JSONResponse
from app.config import MAX_UPLOAD_BYTES, CORS_ORIGINS


class DemoLimitsMiddleware:
    def __init__(self, app):
        self.app = app
        self.requests = defaultdict(deque)

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        path = scope.get('path', '')
        headers = dict(scope.get('headers', []))
        if scope.get('method') not in {'GET', 'HEAD', 'OPTIONS'} and b'origin' in headers:
            origin = headers[b'origin'].decode('latin-1')
            own = scope.get('scheme', 'http') + '://' + headers.get(b'host', b'').decode('latin-1')
            if origin not in CORS_ORIGINS and origin != own:
                return await JSONResponse({'detail': '请求来源不受信任'}, 403)(scope, receive, send)
        body_limit = MAX_UPLOAD_BYTES + 1024 * 1024 if path in {'/api/file/parse', '/api/knowledge/upload'} else 2 * 1024 * 1024
        try:
            content_length = int(headers.get(b'content-length', b'0'))
        except ValueError:
            return await JSONResponse({'detail': '请求长度不合法'}, 400)(scope, receive, send)
        if content_length > body_limit:
            return await JSONResponse({'detail': '请求内容超过大小限制'}, 413)(scope, receive, send)
        if path.startswith('/api/') and scope.get('method') != 'OPTIONS' and os.getenv('RATE_LIMIT_ENABLED', 'true') != 'false':
            now = time.monotonic()
            # Do not trust arbitrary X-Forwarded-For on a local demonstration.
            client = (scope.get('client') or ('local', 0))[0]
            category = path if path.startswith('/api/auth/') else '/api'
            limit = 15 if category in {'/api/auth/login', '/api/auth/register', '/api/auth/guest'} else 120
            events = self.requests[(client, category)]
            while events and events[0] < now - 60:
                events.popleft()
            if len(events) >= limit:
                return await JSONResponse({'detail': '操作过于频繁，请稍后再试'}, 429, headers={'Retry-After': '60'})(scope, receive, send)
            events.append(now)
            if len(self.requests) > 2048:
                self.requests = defaultdict(deque, {key: value for key, value in self.requests.items() if value and value[-1] > now - 60})
        # Buffer only bounded bodies; this also protects chunked requests without
        # Content-Length before Starlette's multipart parser spools any files.
        if scope.get('method') in {'POST', 'PUT', 'PATCH'}:
            parts, size = [], 0
            while True:
                message = await receive()
                if message['type'] == 'http.disconnect':
                    return
                size += len(message.get('body', b''))
                if size > body_limit:
                    return await JSONResponse({'detail': '请求内容超过大小限制'}, 413)(scope, receive, send)
                parts.append(message)
                if not message.get('more_body', False):
                    break
            index = 0
            async def bounded_receive():
                nonlocal index
                if index < len(parts):
                    message = parts[index]
                    index += 1
                    return message
                return await receive()
        else:
            bounded_receive = receive

        async def safe_send(message):
            if message['type'] == 'http.response.start':
                extra = [(b'x-content-type-options', b'nosniff'), (b'referrer-policy', b'no-referrer')]
                if path.startswith('/api/'):
                    extra.append((b'cache-control', b'no-store'))
                message = {**message, 'headers': list(message.get('headers', [])) + extra}
            await send(message)
        await self.app(scope, bounded_receive, safe_send)

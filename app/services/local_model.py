"""Local compatibility checks. Never installs, pulls, redirects, or uses proxies."""
import ipaddress
import re
from urllib.parse import urlsplit

import httpx


def validate_local_endpoint(base: str) -> str:
    value = str(base).strip().rstrip('/')
    if re.search(r'[\x00-\x20\x7f]', value):
        raise ValueError('本机模型地址不能包含空白或控制字符')
    try:
        url = urlsplit(value)
        host = url.hostname
        loopback = host == 'localhost' or bool(host and ipaddress.ip_address(host).is_loopback)
        _ = url.port  # Validate malformed ports before making a request.
    except ValueError:
        loopback = False
    if (not loopback or url.scheme not in {'http', 'https'} or
            url.username or url.password or url.query or url.fragment or
            url.path != '/v1'):
        raise ValueError('本机模型地址必须是回环地址，例如 http://127.0.0.1:11434/v1')
    return value


def validate_local_model(model: str) -> str:
    value = str(model).strip()
    if (not value or len(value) > 200 or re.search(r'[\s\x00-\x1f\x7f]', value) or
            re.search(r'(?:^|[:/._-])cloud(?:$|[:/._-])', value, re.I)):
        raise ValueError('请选择已下载的本机模型，不支持 cloud 云端模型')
    return value


def inspect_local_models(base: str, selected: str) -> dict:
    """Read model metadata only; do not load a model or send teaching content."""
    try:
        endpoint = validate_local_endpoint(base)
        model = validate_local_model(selected)
    except ValueError as exc:
        return {'status': 'invalid_config', 'message': str(exc), 'models': []}
    try:
        with httpx.Client(timeout=4, trust_env=False, follow_redirects=False) as client:
            with client.stream('GET', endpoint + '/models') as response:
                response.raise_for_status()
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 512 * 1024:
                        raise ValueError('Oversized model list')
        import json
        data = json.loads(body)
        rows = data.get('data') if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise ValueError('Invalid model list')
        models = []
        for row in rows[:500]:
            if not isinstance(row, dict) or not isinstance(row.get('id'), str):
                continue
            try:
                name = validate_local_model(row['id'])
            except ValueError:
                continue
            if name not in models:
                models.append(name)
        found = model in models
        return {'status': 'ready' if found else 'model_missing',
                'message': '服务已连接，已找到配置的模型。' if found else '服务已连接，但未找到配置的本机模型。',
                'models': models}
    except httpx.HTTPStatusError as exc:
        return {'status': 'unavailable', 'message': f'模型列表接口返回 HTTP {exc.response.status_code}，请检查兼容服务。', 'models': []}
    except (httpx.HTTPError, ValueError):
        return {'status': 'unavailable', 'message': '未连接到本机模型服务，请先启动 Ollama 或 LM Studio 的本机服务。', 'models': []}

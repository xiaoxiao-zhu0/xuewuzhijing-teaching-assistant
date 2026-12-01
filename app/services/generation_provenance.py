"""Bind per-request generation labels to their server-produced content/owner."""
import hashlib
import hmac
import json
from app.config import JWT_SECRET_KEY, LLM_MODE

FIELDS = ('mode', 'is_template', 'generation_status', 'fallback_reason')


def proof(content, meta, username):
    data = json.dumps([username, content, {k: meta.get(k) for k in FIELDS}],
                      ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    return hmac.new(JWT_SECRET_KEY.encode(), data, hashlib.sha256).hexdigest()


def verified_meta(content, meta, username, proof_key='generation_proof'):
    result = dict(meta or {})
    valid = bool(result.get(proof_key)) and hmac.compare_digest(str(result[proof_key]), proof(content, result, username))
    result['username'] = username
    result['mode'] = LLM_MODE
    if not valid or LLM_MODE == 'offline':
        result['is_template'] = True
        result['generation_status'] = 'template' if LLM_MODE == 'offline' else 'unverified_draft'
        if not valid:
            result['fallback_reason'] = '未验证的结构化草稿，可能包含教学模板，请核对内容'
    result.pop('generation_proof', None)
    result.pop('lesson_proof', None)
    return result

"""Bound local-demo disk growth; count artifacts, revisions, and DB payloads."""
from pathlib import Path
import hashlib
import json
import shutil
from fastapi import HTTPException
from sqlalchemy import func
from app.config import DATA_DIR, UPLOAD_DIR, COURSEWARE_DIR, COURSEWARE_MANIFEST_DIR, MAX_USER_STORAGE_BYTES, MAX_TOTAL_STORAGE_BYTES
from app.database import SessionLocal
from app.storage import resolve_storage_path


def _size(paths):
    total = 0
    for path in set(paths):
        try:
            if path.is_file() and not path.is_symlink():
                total += path.stat().st_size
        except OSError:
            continue
    return total


def storage_usage(username):
    scope = hashlib.sha256(username.encode()).hexdigest()[:32]
    paths = [p for category in ('chat', 'knowledge') for p in (Path(UPLOAD_DIR)/category/scope).glob('*')]
    for file in Path(COURSEWARE_MANIFEST_DIR).glob('*.json'):
        try:
            manifest = json.loads(file.read_text(encoding='utf-8'))
            if manifest.get('generation_meta', {}).get('username') != username:
                continue
            identity = manifest['courseware_id']
            if Path(identity).name != identity or '/' in identity or '\\' in identity:
                continue
            paths.extend(Path(COURSEWARE_DIR).glob(identity + '.*'))
            paths.extend((Path(COURSEWARE_DIR)/'revisions'/identity).rglob('*'))
            paths.extend((Path(COURSEWARE_DIR)/'previews'/identity).rglob('*'))
            paths.append(file)
            def collect(value):
                if isinstance(value, str):
                    try: paths.append(resolve_storage_path(value))
                    except HTTPException: pass
                elif isinstance(value, list):
                    for v in value: collect(v)
            for value in manifest.get('artifacts', {}).values(): collect(value)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    with SessionLocal() as db:
        from app.models.knowledge import Knowledge
        from app.models.knowledge_chunk import KnowledgeChunk
        from app.models.upload_asset import UploadAsset
        from app.models.lesson_project import LessonProject
        payload = int(db.query(func.coalesce(func.sum(func.length(Knowledge.content)), 0)).filter_by(username=username).scalar()) * 4
        payload += int(db.query(func.coalesce(func.sum(func.length(UploadAsset.parsed_content)), 0)).filter_by(username=username).scalar()) * 4
        payload += int(db.query(func.coalesce(func.sum(func.length(LessonProject.payload)), 0)).filter_by(username=username).scalar()) * 4
        payload += int(db.query(func.coalesce(func.sum(func.length(KnowledgeChunk.embedding) + 4 * func.length(KnowledgeChunk.content)), 0))
                       .join(Knowledge, Knowledge.id == KnowledgeChunk.knowledge_id).filter(Knowledge.username == username).scalar())
    return {'user_bytes': _size(paths) + payload, 'user_limit_bytes': MAX_USER_STORAGE_BYTES,
            'total_bytes': _size(DATA_DIR.rglob('*')), 'total_limit_bytes': MAX_TOTAL_STORAGE_BYTES,
            'disk_free_bytes': shutil.disk_usage(DATA_DIR).free,
            'database_accounting': '正文按每字符4字节估计，向量按实际字节；全局含数据库、日志和缓存',
            'encrypted_at_rest': False}


def assert_storage_available(username, reserve=0):
    usage = storage_usage(username)
    if usage['user_bytes'] + reserve > usage['user_limit_bytes']:
        raise HTTPException(413, '个人资料空间不足，请清理资料或不再需要的导出文件')
    if usage['total_bytes'] + reserve > usage['total_limit_bytes'] or usage['disk_free_bytes'] < reserve + 64 * 1024 * 1024:
        raise HTTPException(507, '本机演示存储空间不足，请由维护者预览清理缓存后重试')
    return usage

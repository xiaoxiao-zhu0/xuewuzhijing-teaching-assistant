"""Offline SQLite backup/restore and explicit legacy ownership maintenance.

Stop the application before using this tool so files and database agree.
Never imports application configuration or reads .env / signing keys.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import sqlite3
import stat
import tempfile
import uuid
import zipfile
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 1024 * 1024 * 1024
MAX_ENTRIES = 20000
PRIVATE_EXCLUDED = {'.secrets', 'logs', '.trash', 'trash', '__pycache__'}


def safe_key(value):
    if not isinstance(value, str) or not value or '\\' in value or ':' in value or '\x00' in value:
        raise ValueError('Unsafe archive path')
    path = PurePosixPath(value)
    if path.is_absolute() or any(p in {'..', '.'} for p in path.parts) or str(path) != value:
        raise ValueError('Unsafe archive path')
    if any(part.split('.')[0].upper() in {'CON', 'PRN', 'AUX', 'NUL', *[f'COM{i}' for i in range(10)], *[f'LPT{i}' for i in range(10)]}
           or part.endswith((' ', '.')) for part in path.parts):
        raise ValueError('Non-portable archive path')
    return path


def relative_resource(value, data):
    if not value:
        return value
    text = str(value).replace('\\', '/')
    path = Path(text)
    if path.is_absolute() and path.resolve().is_relative_to(data):
        return path.resolve().relative_to(data).as_posix()
    if path.is_absolute() or PureWindowsPath(value).is_absolute():
        if '/data/' not in text:
            raise ValueError('A stored artifact is outside the data directory; review before migrating')
        text = text.rsplit('/data/', 1)[1]
    safe_key(text)
    return text


def normalize_metadata(value, data, key=''):
    if isinstance(value, dict):
        return {name: normalize_metadata(item, data, 'file_path' if key == 'artifacts' else name)
                for name, item in value.items()}
    if isinstance(value, list):
        return [normalize_metadata(item, data, key) for item in value]
    if isinstance(value, str) and key in {'file_path', 'filepath'}:
        return relative_resource(value, data)
    return value


@contextmanager
def read_db(path):
    if not path.is_file():
        raise ValueError('Database does not exist; select the actual SQLite database with --database')
    connection = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def write_db(path):
    connection = sqlite3.connect(path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def normalize_database(snapshot, data):
    with write_db(snapshot) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table, column in [('knowledge', 'file_path'), ('upload_assets', 'storage_key')]:
            if table not in tables:
                continue
            columns = {row[1] for row in db.execute(f'PRAGMA table_info({table})')}
            if column not in columns:
                continue
            for identity, value in db.execute(f'SELECT id, {column} FROM {table}').fetchall():
                if value:
                    db.execute(f'UPDATE {table} SET {column}=? WHERE id=?', (relative_resource(value, data), identity))
        if 'revoked_tokens' in tables:
            db.execute('DELETE FROM revoked_tokens')
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Database integrity check failed')


def backup(data, database, output):
    data, database, output = data.resolve(), database.resolve(), output.resolve()
    if output.exists():
        raise ValueError('Backup output already exists; choose a new filename')
    if output.is_relative_to(data):
        raise ValueError('Store the archive outside the data directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    files, total = {}, 0
    with tempfile.TemporaryDirectory(prefix='teaching-backup-') as temporary:
        snapshot = Path(temporary) / 'snapshot.db'
        with read_db(database) as source, write_db(snapshot) as destination:
            source.backup(destination)
        normalize_database(snapshot, data)
        staged = output.with_name(output.name + '.partial-' + uuid.uuid4().hex)
        try:
            with zipfile.ZipFile(staged, 'x', zipfile.ZIP_DEFLATED) as archive:
                def put(key, payload):
                    nonlocal total
                    safe_key(key)
                    total += len(payload)
                    if total > MAX_BYTES or len(files) >= MAX_ENTRIES:
                        raise ValueError('Backup exceeds local transfer limits (1 GiB / 20000 files)')
                    files[key] = {'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
                    archive.writestr(key, payload)
                put('database/test.db', snapshot.read_bytes())
                for path in sorted(data.rglob('*')):
                    relative = path.relative_to(data)
                    if any(part in PRIVATE_EXCLUDED for part in relative.parts) or not path.is_file():
                        continue
                    if path.is_symlink() or not path.resolve().is_relative_to(data):
                        raise ValueError('Symbolic links are not supported in portable backups')
                    if relative.parts[0] == 'database' or path.resolve() == database:
                        continue
                    if path.suffix.lower() in {'.db', '.sqlite', '.sqlite3', '.pem', '.key', '.log'} or path.name.endswith(('-wal', '-shm')) or path.name.startswith('.env'):
                        continue
                    if path.stat().st_size > MAX_BYTES - total:
                        raise ValueError('Backup exceeds local transfer limits')
                    payload = path.read_bytes()
                    if relative.parts[0] == 'courseware' and relative.suffix == '.json':
                        metadata = json.loads(payload.decode('utf-8-sig'))
                        payload = json.dumps(normalize_metadata(metadata, data), ensure_ascii=False, indent=2).encode()
                    put(relative.as_posix(), payload)
                manifest = {'format': 'teaching-portable', 'version': 1,
                            'created_at': datetime.now(timezone.utc).isoformat(), 'database': 'database/test.db',
                            'files': files, 'signing_keys_included': False}
                archive.writestr('backup-manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
            os.replace(staged, output)
        finally:
            staged.unlink(missing_ok=True)
    return {'output': str(output), 'files': len(files), 'bytes': total,
            'private_data': True, 'encrypted': False, 'sessions_require_login': True}


def restore(archive_path, target):
    target = target.resolve()
    if target.exists():
        raise ValueError('Restore requires a new directory; existing data will never be overwritten')
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.restore-', dir=target.parent))
    try:
        with zipfile.ZipFile(archive_path) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if len(entries) > MAX_ENTRIES + 1 or sum(entry.file_size for entry in entries) > MAX_BYTES + 10*1024*1024:
                raise ValueError('Archive exceeds restore limits')
            if len(names) != len(set(name.casefold() for name in names)):
                raise ValueError('Duplicate archive paths')
            for entry in entries:
                safe_key(entry.filename)
                if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16):
                    raise ValueError('Archive directories/links are unsupported')
            manifest_info = archive.getinfo('backup-manifest.json')
            if manifest_info.file_size > 10*1024*1024:
                raise ValueError('Manifest is too large')
            manifest = json.loads(archive.read(manifest_info))
            if manifest.get('format') != 'teaching-portable' or manifest.get('version') != 1:
                raise ValueError('Unsupported backup format')
            files = manifest.get('files', {})
            if set(names) != set(files) | {'backup-manifest.json'} or manifest.get('database') != 'database/test.db' or 'database/test.db' not in files:
                raise ValueError('Backup inventory mismatch')
            for key, spec in files.items():
                path = stage.joinpath(*safe_key(key).parts)
                if any(part in PRIVATE_EXCLUDED for part in PurePosixPath(key).parts):
                    raise ValueError('Private configuration may not be restored')
                info = archive.getinfo(key)
                if info.file_size != spec['bytes']:
                    raise ValueError('Backup size mismatch')
                payload = archive.read(info)
                if hashlib.sha256(payload).hexdigest() != spec['sha256']:
                    raise ValueError('Backup checksum mismatch')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(payload)
        with read_db(stage / 'database/test.db') as db:
            if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('Restored database integrity check failed')
        os.rename(stage, target)
        return {'restored': str(target), 'files': len(files), 'login_required': True}
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def inventory(data, database):
    result = {'courseware': [], 'knowledge': [], 'dialogues': [], 'courses': []}
    with read_db(database) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ('knowledge', 'dialogues', 'courses'):
            if table not in tables:
                continue
            columns = {row[1] for row in db.execute(f'PRAGMA table_info({table})')}
            title = next((v for v in ('title', 'name') if v in columns), 'id')
            owner = 'username' if 'username' in columns else 'NULL'
            result[table] = [dict(row) for row in db.execute(f'SELECT id, {title} AS title, {owner} AS owner FROM {table}')]
    for path in sorted((data/'courseware/manifests').glob('*.json')):
        value = json.loads(path.read_text(encoding='utf-8-sig'))
        meta = value.get('generation_meta') or {}
        result['courseware'].append({'id': path.stem, 'title': value.get('title'), 'owner': meta.get('username') or meta.get('owner')})
    return result


def claim(data, database, kind, identity, username):
    if kind not in {'courseware', 'knowledge', 'dialogues', 'courses'}:
        raise ValueError('Unsupported record kind')
    if kind == 'courseware':
        if len(PurePosixPath(identity).parts) != 1:
            raise ValueError('Invalid courseware ID')
        safe_key(identity)
    elif not identity.isdecimal():
        raise ValueError('Numeric record ID required')
    items = inventory(data, database)[kind]
    record = next((item for item in items if str(item['id']) == identity), None)
    if record is None or record.get('owner'):
        raise ValueError('Only existing records with no owner may be claimed')
    with read_db(database) as db:
        if not db.execute("SELECT 1 FROM users WHERE username=? AND status='active'", (username,)).fetchone():
            raise ValueError('Target must be an existing active registered account; start the app once to upgrade schema first')
    output = ROOT/'.runtime/backups'/f'before-claim-{uuid.uuid4().hex}.zip'
    backup(data, database, output)
    if kind == 'courseware':
        path = data/'courseware/manifests'/f'{identity}.json'
        payload = json.loads(path.read_text(encoding='utf-8-sig'))
        payload.setdefault('generation_meta', {})['username'] = username
        payload['generation_meta']['ownership_migrated_at'] = datetime.now(timezone.utc).isoformat()
        temp = path.with_suffix('.json.partial')
        try:
            temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
    else:
        with write_db(database) as db:
            changed = db.execute(f"UPDATE {kind} SET username=? WHERE id=? AND (username IS NULL OR username='')", (username, int(identity))).rowcount
            if changed != 1:
                raise ValueError('Record ownership changed; retry after stopping the app')
    return {'claimed': identity, 'kind': kind, 'username': username, 'backup': str(output)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('backup', 'inventory', 'claim'):
        command = sub.add_parser(action)
        command.add_argument('--data-dir', type=Path, default=ROOT/'data')
        command.add_argument('--database', type=Path, help='Defaults to DATA_DIR/database/test.db; .env is not read')
        if action == 'backup':
            command.add_argument('--output', type=Path, required=True)
        if action == 'claim':
            command.add_argument('--kind', choices=('courseware', 'knowledge', 'dialogues', 'courses'), required=True)
            command.add_argument('--id', required=True)
            command.add_argument('--username', required=True)
    command = sub.add_parser('restore')
    command.add_argument('--archive', type=Path, required=True)
    command.add_argument('--target', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == 'restore':
            result = restore(args.archive, args.target)
        else:
            data = args.data_dir.resolve()
            database = (args.database or data/'database/test.db').resolve()
            if args.action == 'backup':
                result = backup(data, database, args.output)
            elif args.action == 'inventory':
                result = inventory(data, database)
            else:
                result = claim(data, database, args.kind, args.id, args.username)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, sqlite3.Error, zipfile.BadZipFile, KeyError) as exc:
        parser.exit(1, f'Maintenance failed: {exc}\n')


if __name__ == '__main__':
    main()

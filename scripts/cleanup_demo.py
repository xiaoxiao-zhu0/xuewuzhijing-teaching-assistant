"""Offline cleanup: preview first; apply only the unchanged, allowlisted files.

Saved courseware, knowledge documents, registered-user uploads, exports and
backups are never cleanup candidates. Guest attachments require an opt-in flag.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import time


def _safe(data, value):
    path = data / value
    if path.is_symlink() or not path.resolve().is_relative_to(data.resolve()):
        raise ValueError('Cleanup target is outside the selected data directory')
    return path


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preview(data, database, days=7, guests=False):
    if days < 1:
        raise ValueError('Retention must be at least one day')
    data = data.resolve()
    cutoff = time.time() - days * 86400
    items = []
    def add(path, kind, asset_id=None):
        path = _safe(data, path.relative_to(data).as_posix())
        if not path.is_file() or path.stat().st_mtime >= cutoff:
            return
        items.append({'path': path.relative_to(data).as_posix(), 'kind': kind,
                      'size': path.stat().st_size, 'sha256': _digest(path), 'asset_id': asset_id})
    for path in (data / '.trash').glob('*'):
        add(path, 'trash')
    for path in (data / 'courseware' / 'previews').glob('*/slide_*.png'):
        add(path, 'preview')
    if guests:
        with closing(sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)) as db, db:
            for identity, key, created in db.execute("SELECT id, storage_key, created_at FROM upload_assets WHERE username LIKE 'guest:%'"):
                if created and datetime.fromisoformat(created).replace(tzinfo=timezone.utc).timestamp() < cutoff:
                    add(_safe(data, key), 'guest_upload', identity)
    return {'schema': 1, 'data_dir': str(data), 'database': str(database.resolve()),
            'cutoff': cutoff, 'include_guest_uploads': guests, 'items': items,
            'total_bytes': sum(i['size'] for i in items)}


def apply_plan(plan):
    data = Path(plan['data_dir']).resolve()
    database = _safe(data, Path(plan['database']).resolve().relative_to(data).as_posix())
    deleted, skipped, pending = 0, 0, 0
    for item in plan['items']:
        path = _safe(data, item['path'])
        relative = path.relative_to(data)
        kind = item['kind']
        valid = (kind == 'trash' and len(relative.parts) == 2 and relative.parts[0] == '.trash') or (
            kind == 'preview' and len(relative.parts) == 4 and relative.parts[:2] == ('courseware', 'previews')
            and relative.name.startswith('slide_') and relative.suffix == '.png')
        if not path.is_file() or path.stat().st_mtime >= plan['cutoff'] or _digest(path) != item['sha256']:
            skipped += 1; continue
        if kind == 'guest_upload' and plan.get('include_guest_uploads'):
            with closing(sqlite3.connect(database)) as db, db:
                row = db.execute('SELECT username, storage_key, created_at FROM upload_assets WHERE id=?', (item['asset_id'],)).fetchone()
                if not row or not row[0].startswith('guest:') or _safe(data, row[1]) != path or not row[2] or datetime.fromisoformat(row[2]).replace(tzinfo=timezone.utc).timestamp() >= plan['cutoff']:
                    skipped += 1; continue
                if relative.parts[:2] != ('uploads', 'chat'):
                    raise ValueError('Guest cleanup only accepts chat uploads')
                db.execute('UPDATE upload_assets SET deletion_pending=1 WHERE id=?', (item['asset_id'],))
                db.commit()
                try:
                    path.unlink()
                except OSError:
                    pending += 1; continue
                db.execute('DELETE FROM upload_assets WHERE id=? AND deletion_pending=1', (item['asset_id'],))
                db.commit()
                deleted += 1
            continue
        if not valid:
            raise ValueError('Cleanup plan contains a non-allowlisted file')
        try:
            path.unlink(); deleted += 1
        except OSError:
            pending += 1
    return {'deleted': deleted, 'skipped_changed_or_missing': skipped, 'pending': pending}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    command = sub.add_parser('preview')
    command.add_argument('--data-dir', type=Path, required=True)
    command.add_argument('--database', type=Path)
    command.add_argument('--days', type=int, default=7)
    command.add_argument('--include-expired-guest-uploads', action='store_true')
    command.add_argument('--output', type=Path, required=True)
    command = sub.add_parser('apply')
    command.add_argument('--plan', type=Path, required=True)
    command.add_argument('--app-stopped', action='store_true', required=True)
    args = parser.parse_args()
    if args.action == 'preview':
        result = preview(args.data_dir, args.database or args.data_dir / 'database' / 'test.db', args.days, args.include_expired_guest_uploads)
        with args.output.open('x', encoding='utf-8') as output:
            json.dump(result, output, ensure_ascii=False, indent=2)
        print(json.dumps({'candidate_files': len(result['items']), 'bytes': result['total_bytes'], 'applied': False}))
    else:
        result = apply_plan(json.loads(args.plan.read_text(encoding='utf-8')))
        print(json.dumps(result))


if __name__ == '__main__':
    main()

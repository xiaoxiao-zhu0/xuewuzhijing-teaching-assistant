import json
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from scripts.cleanup_demo import preview, apply_plan


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='cleanup-test-')
        self.addCleanup(self.temporary.cleanup)
        self.data = Path(self.temporary.name)
        self.database = self.data/'database/test.db'
        self.database.parent.mkdir()
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('CREATE TABLE upload_assets(id TEXT PRIMARY KEY, username TEXT, storage_key TEXT, created_at TEXT, deletion_pending BOOLEAN DEFAULT 0)')

    def file(self, key, content=b'cached', old=True):
        path = self.data/key; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(content)
        if old: os.utime(path, (time.time()-9*86400, time.time()-9*86400))
        return path

    def test_preview_does_not_delete_and_apply_preserves_sources_and_changed_files(self):
        trash = self.file('.trash/old')
        changed = self.file('courseware/previews/lesson/slide_001.png')
        kept = self.file('uploads/chat/owner/source.txt')
        saved = self.file('courseware/lesson.pptx')
        plan = preview(self.data, self.database)
        self.assertEqual(len(plan['items']), 2)
        self.assertTrue(trash.exists())
        changed.write_bytes(b'changed since preview')
        result = apply_plan(plan)
        self.assertEqual(result, {'deleted': 1, 'skipped_changed_or_missing': 1, 'pending': 0})
        self.assertTrue(kept.exists()); self.assertTrue(saved.exists()); self.assertTrue(changed.exists())

    def test_plan_rejects_private_source_files_and_path_traversal(self):
        source = self.file('uploads/chat/owner/source.txt')
        from scripts.cleanup_demo import _digest
        plan = preview(self.data, self.database)
        plan['items'] = [{'path': source.relative_to(self.data).as_posix(), 'kind': 'trash', 'sha256': _digest(source)}]
        with self.assertRaises(ValueError): apply_plan(plan)
        plan['items'][0]['path'] = '../outside.txt'
        with self.assertRaises(ValueError): apply_plan(plan)
        self.assertTrue(source.exists())

    def test_guest_cleanup_opt_in_and_locked_file_retains_intent(self):
        path = self.file('uploads/chat/guest-scope/guest.txt')
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('INSERT INTO upload_assets(id, username, storage_key, created_at) VALUES(?,?,?,?)',
                       ('guest1', 'guest:synthetic', path.relative_to(self.data).as_posix(), '2020-01-01T00:00:00'))
        self.assertFalse(preview(self.data, self.database)['items'])
        plan = preview(self.data, self.database, guests=True)
        with patch.object(Path, 'unlink', side_effect=PermissionError('locked')):
            result = apply_plan(plan)
        self.assertEqual(result['pending'], 1)
        with closing(sqlite3.connect(self.database)) as db, db:
            self.assertEqual(db.execute('SELECT deletion_pending FROM upload_assets WHERE id=?', ('guest1',)).fetchone()[0], 1)
        self.assertEqual(apply_plan(plan)['deleted'], 1)


if __name__ == '__main__': unittest.main()

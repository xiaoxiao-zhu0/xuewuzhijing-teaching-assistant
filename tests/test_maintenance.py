"""Real restore/ownership checks using disposable files; never opens live data."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import data_tool
from scripts.package_demo import package


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='teaching-maintenance-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = self.root/'data'
        self.data.mkdir()
        self.database = self.data/'database/test.db'
        self.database.parent.mkdir()
        with data_tool.write_db(self.database) as db:
            db.executescript("CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT, status TEXT);"
                             "INSERT INTO users VALUES(1,'student','active');"
                             "CREATE TABLE knowledge(id INTEGER PRIMARY KEY, username TEXT, title TEXT, file_path TEXT, content TEXT);"
                             "INSERT INTO knowledge VALUES(1,NULL,'legacy','D:\\old\\data\\uploads\\sample.txt','private content');")
        for key, payload in [('uploads/sample.txt', 'private content'), ('.secrets/jwt.key', 'DO-NOT-SHARE'),
                             ('logs/old.log', 'DO-NOT-SHARE'), ('courseware/manifests/legacy.json', json.dumps({
                                 'title': '历史课件', 'artifacts': {'ppt': r'D:\old\data\courseware\legacy.pptx'},
                                 'interactive_content': [{'filepath': r'D:\old\data\courseware\interactive\test.html'}]}))]:
            path = self.data/key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(payload, encoding='utf-8')

    def test_backup_restore_preserves_content_normalizes_paths_and_excludes_secrets(self):
        archive = self.root/'portable.zip'
        data_tool.backup(self.data, self.database, archive)
        target = self.root/'relocated'
        data_tool.restore(archive, target)
        self.assertEqual((target/'uploads/sample.txt').read_text(), 'private content')
        self.assertFalse((target/'.secrets').exists())
        self.assertFalse((target/'logs').exists())
        metadata = json.loads((target/'courseware/manifests/legacy.json').read_text(encoding='utf-8'))
        self.assertEqual(metadata['artifacts']['ppt'], 'courseware/legacy.pptx')
        self.assertEqual(metadata['interactive_content'][0]['filepath'], 'courseware/interactive/test.html')
        with data_tool.read_db(target/'database/test.db') as db:
            self.assertEqual(db.execute('SELECT file_path, content FROM knowledge').fetchone(), ('uploads/sample.txt', 'private content'))
        with data_tool.read_db(self.database) as db:
            self.assertTrue(db.execute('SELECT file_path FROM knowledge').fetchone()[0].startswith('D:'))
        with self.assertRaises(ValueError):
            data_tool.restore(archive, target)

    def test_restore_rejects_zip_slip_and_tampering(self):
        good = self.root/'good.zip'
        data_tool.backup(self.data, self.database, good)
        tampered = self.root/'tampered.zip'
        with zipfile.ZipFile(good) as source, zipfile.ZipFile(tampered, 'w') as dest:
            for entry in source.infolist():
                dest.writestr(entry, b'tampered' if entry.filename == 'uploads/sample.txt' else source.read(entry))
        with self.assertRaises(ValueError):
            data_tool.restore(tampered, self.root/'tampered-output')
        self.assertFalse((self.root/'tampered-output').exists())
        bad = self.root/'bad.zip'
        with zipfile.ZipFile(bad, 'w') as archive:
            archive.writestr('../escape.txt', b'bad')
        with self.assertRaises(ValueError):
            data_tool.restore(bad, self.root/'bad-output')
        self.assertFalse((self.root/'escape.txt').exists())
        for path in (r'D:\evil', '/absolute', 'a/../b', 'a//b', 'CON.txt', 'a/COM1'):
            with self.assertRaises(ValueError):
                data_tool.safe_key(path)

    def test_claim_is_explicit_backed_up_and_never_reassigns_owned_data(self):
        self.assertIsNone(data_tool.inventory(self.data, self.database)['knowledge'][0]['owner'])
        with patch.object(data_tool, 'ROOT', self.root):
            with self.assertRaises(ValueError):
                data_tool.claim(self.data, self.database, 'knowledge', '1', 'missing')
            result = data_tool.claim(self.data, self.database, 'knowledge', '1', 'student')
            self.assertTrue(Path(result['backup']).is_file())
            with self.assertRaises(ValueError):
                data_tool.claim(self.data, self.database, 'knowledge', '1', 'student')
        with data_tool.read_db(self.database) as db:
            self.assertEqual(db.execute('SELECT username FROM knowledge').fetchone()[0], 'student')

    def test_share_package_contains_no_private_files(self):
        archive = self.root/'source.zip'
        self.assertGreater(package(archive), 20)
        with zipfile.ZipFile(archive) as source:
            names = source.namelist()
            self.assertIn('.env.example', names)
            self.assertIn('scripts/run_demo.py', names)
            self.assertFalse(any(name.startswith(('data/', '.runtime/', 'uploads/', 'exports/')) or
                                 name == '.env' or Path(name).suffix in {'.pem', '.key', '.db', '.log'} for name in names))


if __name__ == '__main__':
    unittest.main()

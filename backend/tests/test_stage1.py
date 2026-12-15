import tempfile
import unittest
from careertwin.db import Store
from careertwin.seed import seed


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(self.temp.name)
        seed(self.store)


class ArchiveTests(Fixture):
    def test_seed_and_schema_idempotent(self):
        seed(self.store)
        self.assertEqual(len(self.store.list()),7)
        self.assertEqual(len(self.store.rows('SELECT * FROM migrations')),1)
        self.assertTrue(self.store.resume()['demo'])

    def test_private_is_not_public(self):
        r = self.store.save(kind='source_document',title='内部 secret',body='秘密项目 Python')
        self.assertFalse(any(x['id']==r['id'] for x in self.store.search('秘密 Python')))
        with self.assertRaises(ValueError): self.store.get(r['id'])

    def test_resume_is_complete(self):
        self.assertEqual(len(self.store.resume()['records']),7)

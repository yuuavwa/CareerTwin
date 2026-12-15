import test_stage1
from careertwin.imports import extract, import_document, publish_resume
from careertwin.config import Settings
from careertwin.security import password_hash,verify_password,create_session,authenticated


class WorkflowTests(test_stage1.Fixture):
    def test_review_publish_rollback(self):
        r=self.store.save(kind='experience',title='真实导入',body='待核查',visibility='public')
        with self.assertRaises(ValueError): self.store.transition(r['id'],'published')
        self.store.transition(r['id'],'approved')
        self.store.transition(r['id'],'published')
        self.assertEqual(self.store.get(r['id'])['body'],'待核查')
        self.store.transition(r['id'],'approved')
        self.store.rollback(r['id'],1)
        with self.assertRaises(ValueError): self.store.get(r['id'])

    def test_import_path_and_defaults(self):
        for name in ('../a.md','/etc/passwd','x\\a.md','.env','a.exe'):
            with self.assertRaises(ValueError): extract(name,b'text')
        r=import_document(self.store,'resume.md','中文履历'.encode(),Settings())
        self.assertEqual(r['status'],'draft')
        self.assertEqual(r['visibility'],'private')
        self.assertNotIn(r['id'],{x['id'] for x in self.store.search('中文履历')})

    def test_password_and_session(self):
        hashed=password_hash('a-long-admin-password')
        self.assertTrue(verify_password('a-long-admin-password',hashed))
        self.assertFalse(verify_password('wrong',hashed))
        self.store.execute('INSERT INTO admins VALUES(1,?)',(hashed,))
        token=create_session(self.store,'a-long-admin-password')
        self.assertTrue(authenticated(self.store,token))
        self.assertFalse(authenticated(self.store,'forged'))

    def test_resume_snapshot(self):
        r=publish_resume(self.store)
        self.assertEqual(len(r['data']['records']),7)

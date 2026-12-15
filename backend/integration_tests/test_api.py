"""Requires FastAPI/httpx and parsers; never silently replaces real HTTP tests."""
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from careertwin.config import Settings
from careertwin.main import create_app
from careertwin.security import password_hash


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.app=create_app(Settings(data_dir=Path(self.temp.name)))
        self.client=TestClient(self.app);self.addCleanup(self.client.close)
        self.store=self.app.state.store
        self.store.execute('INSERT INTO admins VALUES(1,?)',(password_hash('integration-password'),))
        self.headers={'X-CareerTwin-Admin':'1'}

    def login(self):
        self.assertEqual(self.client.post('/api/admin/login',headers=self.headers,json={'password':'integration-password'}).status_code,200)

    def test_public_api_and_openapi(self):
        for path in ['profile','projects','resume','skills','graph','patents','certificates']:
            self.assertEqual(self.client.get('/api/public/'+path).status_code,200,path)
        self.assertEqual(self.client.get('/api/openapi.json').status_code,200)
        self.assertEqual(self.client.get('/api/admin/records').status_code,401)

    def test_cookie_csrf_draft_review_and_import(self):
        self.login()
        self.assertEqual(self.client.post('/api/admin/records',json={}).status_code,403)
        data={'kind':'experience','title':'真实资料','body':'本人确认过的描述','visibility':'public'}
        created=self.client.post('/api/admin/records',headers=self.headers,json=data)
        self.assertEqual(created.status_code,200,created.text)
        rid=created.json()['id']
        for status in ['approved','published']:
            response=self.client.post(f'/api/admin/records/{rid}/status',headers=self.headers,json={'status':status})
            self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(any(r['id']==rid for r in self.client.get('/api/public/resume').json()['records']))
        response=self.client.post('/api/admin/import',headers=self.headers,files={'file':('facts.md','中文来源'.encode(),'text/markdown')})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.get('/api/admin/jobs').json()[0]['status'],'completed')

    def test_chat_and_jd_isolation(self):
        report=self.client.post('/api/public/jd/match',json={'text':'Python\nSQLite'}).json()
        answer=self.client.post('/api/public/chat',json={'message':'Python','context':{'jd_report_id':report['id']}})
        self.assertEqual(answer.status_code,200,answer.text)
        session=answer.json()['session_id']
        other=TestClient(self.app)
        self.addCleanup(other.close)
        self.assertEqual(other.post('/api/public/chat',json={'message':'hello','session_id':session}).status_code,403)
        streamed=self.client.post('/api/public/chat',json={'message':'Python','session_id':session,'stream':True})
        self.assertIn('event: done',streamed.text)

    def test_input_and_origin_limits(self):
        self.assertEqual(self.client.post('/api/public/chat',json={'message':'x'*4001}).status_code,422)
        self.assertEqual(self.client.post('/api/public/chat',headers={'Origin':'https://evil.example'},json={'message':'hello'}).status_code,403)

    def test_explicit_publication_scope_and_review(self):
        self.login()
        source=self.store.save(kind='source_document',title='私人原始材料',body='不能公开的原文')
        row=self.store.save(kind='profile',title='真实用户',body='批准的个人简介')
        url=f"/api/admin/records/{row['id']}/publish"
        self.assertEqual(self.client.post(url,headers=self.headers,json={'visibility':'public'}).status_code,400)
        self.store.transition(row['id'],'approved')
        response=self.client.post(url,headers=self.headers,json={'visibility':'private'})
        self.assertEqual(response.status_code,200,response.text)
        self.assertNotIn(row['id'],[r['id'] for r in self.client.get('/api/public/profile').json()])
        response=self.client.post(url,headers=self.headers,json={'visibility':'public'})
        self.assertEqual(response.status_code,200,response.text)
        self.assertIn(row['id'],[r['id'] for r in self.client.get('/api/public/profile').json()])
        self.assertEqual(self.store.get(source['id'],False)['visibility'],'private')
        self.assertNotIn(source['id'],[r['id'] for r in self.client.get('/api/public/resume').json()['records']])
        self.assertEqual(self.client.post(url,headers=self.headers,json={'visibility':'private'}).status_code,200)
        self.assertNotIn(row['id'],[r['id'] for r in self.client.get('/api/public/profile').json()])
        self.assertEqual(self.client.post(url,json={'visibility':'public'}).status_code,403)

    def test_publication_still_validates_private_evidence(self):
        self.login()
        source=self.store.save(kind='source_document',title='私人来源',body='私人证据')
        ev=self.store.add_evidence(source['id'],'私人证据','来源')
        row=self.store.save(kind='profile',title='待发布',body='摘要',data={'evidence_ids':[ev]})
        self.store.transition(row['id'],'approved')
        url=f"/api/admin/records/{row['id']}/publish"
        self.assertEqual(self.client.post(url,headers=self.headers,json={'visibility':'public'}).status_code,400)
        self.assertEqual(self.store.get(row['id'],False)['visibility'],'private')
        self.assertEqual(self.store.get(row['id'],False)['status'],'approved')

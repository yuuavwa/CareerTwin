import asyncio
import json
import os
import sqlite3
import subprocess
import sys
from unittest.mock import patch
import test_stage1
from careertwin.config import Settings
from careertwin.db import canonical_skill
from careertwin.github import analyze_snapshot,SECRET
from careertwin.retrieval import run_tool
from careertwin.security import rate_limit
from careertwin.agent import converse
from careertwin.provider import ProviderError


class SecurityTests(test_stage1.Fixture):
    def test_private_code_cannot_be_promoted_without_repo_permission(self):
        self.store.execute('INSERT INTO github_repositories(id,slug) VALUES(?,?)',('repo','demo/source'))
        repo=self.store.rows('SELECT * FROM github_repositories')[0]
        analyze_snapshot(self.store,repo,'a'*40,{'main.py':'print("public candidate")'},Settings())
        record=[r for r in self.store.list(public=False) if r['data'].get('code')][0]
        self.store.save(id=record['id'],kind=record['kind'],title=record['title'],body=record['body'],data=record['data'],visibility='public')
        self.store.transition(record['id'],'approved');self.store.transition(record['id'],'published')
        self.assertEqual(run_tool(self.store,'search_code',{'query':'public candidate'}),[])
        with self.assertRaises(ValueError): self.store.get(record['id'])
        self.store.execute('UPDATE github_repositories SET public_code=1 WHERE id=?',('repo',))
        self.assertEqual(len(run_tool(self.store,'search_code',{'query':'public candidate'})),1)
        repo=self.store.rows('SELECT * FROM github_repositories')[0]
        analyze_snapshot(self.store,repo,'b'*40,{'main.py':'print("new version")'},Settings())
        self.assertEqual(run_tool(self.store,'search_code',{'query':'public candidate'}),[])
        self.assertEqual(run_tool(self.store,'search_code',{'query':'new version'}),[])

    def test_secret_and_binary_filter(self):
        for value in ['password: verysecretpassword','API_KEY="abcdefghijk"','ghp_'+'a'*30,'-----BEGIN PRIVATE KEY-----']:
            self.assertTrue(SECRET.search(value))
        self.store.execute('INSERT INTO github_repositories(id,slug) VALUES(?,?)',('repo','demo/source'))
        repo=self.store.rows('SELECT * FROM github_repositories')[0]
        result=analyze_snapshot(self.store,repo,'a'*40,{'readme.md':'password: verysecretpassword','x.py':'null\x00bytes'},Settings())
        self.assertEqual(result['file_count'],0)

    def test_rate_buckets_do_not_clear_other_periods(self):
        with patch('careertwin.security.time.time',return_value=200000):
            rate_limit(self.store,'login',1,300)
            rate_limit(self.store,'chat',2,60)
            with self.assertRaises(PermissionError): rate_limit(self.store,'login',1,300)

    def test_patent_ids_redacted_in_resume_and_tools(self):
        self.store.save(kind='patent',title='获授权公开名称',body='公开技术摘要',visibility='public',status='published',data={'sensitive_number':'SECRET','scan_url':'private-file','issuer':'示例机构'})
        self.assertNotIn('sensitive_number',json.dumps(self.store.resume()))
        self.assertNotIn('scan_url',json.dumps(run_tool(self.store,'get_patents',{})))

    def test_aliases_canonical(self):
        self.assertEqual(canonical_skill('Vue 3'),canonical_skill('Vue3'))
        self.assertEqual(canonical_skill('Python3'),canonical_skill('py'))

    def test_model_failure_propagates_without_fallback_claim(self):
        class Broken:
            async def complete(self,*a,**k): raise ProviderError('模型不可用')
        with self.assertRaises(ProviderError):
            asyncio.run(converse(self.store,Settings(provider='deepseek',api_key='test',model='test'),'v','hello',provider=Broken()))

    def test_backup_cli(self):
        backup=os.path.join(self.temp.name,'backup.sqlite3')
        env={**os.environ,'DATA_DIR':self.temp.name,'AI_PROVIDER':'mock'}
        subprocess.run([sys.executable,'-m','careertwin.cli','backup',backup],env=env,check=True,capture_output=True)
        with sqlite3.connect(backup) as db: self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        self.store.save(kind='profile',title='Later',body='post-backup')
        subprocess.run([sys.executable,'-m','careertwin.cli','restore',backup],env=env,check=True,capture_output=True)
        self.assertEqual(len(self.store.list()),7)

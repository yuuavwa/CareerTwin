import json
import test_stage1
from careertwin.config import Settings
from careertwin.github import validate_slug,safe_path,analyze_snapshot
from careertwin.retrieval import run_tool


class RetrievalTests(test_stage1.Fixture):
    def test_graph_and_revocation(self):
        graph=self.store.graph('node_python')
        self.assertTrue(graph['edges'])
        self.store.transition('skill_python','approved')
        graph=self.store.graph()
        self.assertNotIn('node_python',{n['id'] for n in graph['nodes']})
        self.assertFalse(any(e['target']=='node_python' for e in graph['edges']))
        with self.assertRaises(ValueError): run_tool(self.store,'query_skill_graph',{'id':'node_python'})

    def test_fts_chinese_and_tool_policy(self):
        self.assertTrue(self.store.search('中文索引'))
        with self.assertRaises(ValueError): run_tool(self.store,'shell',{'query':'cat /etc/passwd'})
        with self.assertRaises(ValueError): run_tool(self.store,'read_code',{'id':'x','path':'../secret.py'})
        self.assertEqual(run_tool(self.store,'get_project_tree',{}),[])

    def test_github_safe_incremental(self):
        for slug in ('https://github.com/a/b','../a','a/b.git','127.0.0.1/x','a/b/c'):
            with self.assertRaises(ValueError): validate_slug(slug)
        for path in ('../a.py','/etc/a.py','a/.env','node_modules/a.js','secret.json','a\\x.py'):
            self.assertFalse(safe_path(path))
        self.store.execute('INSERT INTO github_repositories(id,slug) VALUES(?,?)',('repo1','demo/example'))
        repo=self.store.rows('SELECT * FROM github_repositories')[0]
        first=analyze_snapshot(self.store,repo,'a'*40,{'src/main.py':'print("hello")','.env':'API_KEY=secret'},Settings())
        self.assertEqual(first['changed'],['src/main.py'])
        repo=self.store.rows('SELECT * FROM github_repositories')[0]
        second=analyze_snapshot(self.store,repo,'a'*40,{'src/main.py':'print("hello")'},Settings())
        self.assertEqual(second['changed'],[])
        self.assertEqual(second['unchanged'],1)
        self.assertEqual(run_tool(self.store,'search_code',{'query':'hello'}),[])
        third=analyze_snapshot(self.store,repo,'b'*40,{},Settings())
        self.assertEqual(third['removed'],['src/main.py'])

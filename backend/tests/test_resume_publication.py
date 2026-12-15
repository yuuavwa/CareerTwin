import tempfile
import unittest
from pathlib import Path
from careertwin.db import Store
from careertwin.seed import seed
from careertwin.resume_publication import plan_resume,publish_source

RESUME='''# 测试用户

基础设施研发

13800000000 user@example.test

## 个人优势

负责云原生研发。

## 专业技能

开发语言：Go、Python。

## 工作经历

### 示例云科技有限公司　　2022—至今

研发方向：存储

### 文件系统　　2023—2026

- 研发 FUSE 与 Kubernetes CSI。

其他：2022 年从零建设配置平台，已投入生产使用。

## 个人项目

sample：https://github.com/test/sample

Go 代理库。

## 专利、认证与教育

第一发明人已授权：CN111B《存储方法》。

智能云 Token 运营工程师认证，2026.10—2028.10。

示例大学　计算机　本科

英语 CET-6；曾获网宿优秀导师、创新奖及优秀员工等奖项。
'''


class PublicationTests(unittest.TestCase):
    def test_plan_distinguishes_company_github_and_credentials(self):
        plan=plan_resume(RESUME)
        work=[r for r in plan if r['kind']=='work_project']
        personal=[r for r in plan if r['kind']=='personal_project']
        self.assertEqual(len(work),2)
        self.assertEqual(len(personal),1)
        self.assertTrue(all(r['data']['organization']=='示例云科技有限公司' for r in work))
        self.assertTrue(all('github_url' not in r['data'] for r in work))
        self.assertEqual(personal[0]['data']['github_url'],'https://github.com/test/sample')
        awards=[r for r in plan if r['data'].get('type')=='award']
        self.assertEqual({r['title'] for r in awards},{'优秀导师','创新奖','优秀员工'})
        self.assertEqual(len([r for r in plan if r['data'].get('type')=='certification']),1)
        self.assertNotIn('13800000000',str(plan))
        self.assertIn('示例大学',next(r['data']['education'] for r in plan if r['kind']=='profile'))

    def test_publish_only_summaries_with_public_evidence_and_graph(self):
        with tempfile.TemporaryDirectory() as directory:
            store=Store(Path(directory));seed(store)
            source=store.save(kind='source_document',title='latest.md',body=RESUME,data={'source_path':'latest.md'})
            patent=store.save(kind='patent',title='存储方法',body='第一发明人；材料记载已授权。',
                              data={'first_inventor':'测试用户','status':'已授权','source_document_id':source['id']})
            old=store.save(kind='patent',title='旧专利',body='历史条目',status='published',visibility='public',id='local_old')
            result=publish_source(store,source['id'])
            self.assertEqual(result['work_project'],2)
            self.assertEqual(result['certificate'],5)
            self.assertEqual(len(store.list(['patent'])),1)
            self.assertFalse(any(r['demo'] for r in store.list()))
            self.assertEqual(store.get(source['id'],False)['visibility'],'private')
            self.assertEqual(store.get(old['id'],False)['visibility'],'private')
            self.assertNotIn('13800000000',str(store.resume()))
            self.assertTrue(store.evidence())
            self.assertTrue(store.graph()['edges'])
            for row in store.resume()['records']:
                self.assertTrue(store.get(row['id'],False)['data'].get('evidence_ids'))
            for edge in store.graph()['edges']:
                self.assertIn(edge['evidence_id'],{e['id'] for e in store.evidence()})

import tempfile
import unittest
from pathlib import Path
from careertwin.config import Settings
from careertwin.db import Store
from careertwin.local_archive import import_archive


class ArchiveTests(unittest.TestCase):
    def test_private_traceable_repeatable_and_preserves_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)/'source'
            root.mkdir()
            (root/'resume.md').write_text('''# 测试用户

研发

## 个人优势

私有经历标记

## 专业技能

开发语言：Go、Python。

## 工作经历

### 示例科技有限公司  2022—至今

参与平台研发。

### 存储服务  2023—2026

实现缓存功能。

## 个人项目

sample：https://github.com/test/sample

项目描述
''')
            (root/'cert.png').write_bytes(b'not processed')
            (root/'escape.md').symlink_to('/etc/passwd')
            (root/'bad.pdf').write_bytes(b'not a pdf')
            store = Store(Path(directory)/'db')
            settings = Settings(provider='mock')
            report = import_archive(store, root, 'resume.md', settings)
            self.assertEqual(report['created']['work_project'], 1)
            self.assertEqual(report['created']['experience'], 1)
            self.assertEqual(report['created']['personal_project'], 1)
            self.assertEqual(len(report['skipped']), 2)
            self.assertEqual(len(report['errors']), 1)
            self.assertEqual(store.search('私有经历标记'), [])
            self.assertEqual(store.resume()['records'], [])
            for row in store.list(public=False):
                self.assertEqual((row['visibility'],row['status'],row['demo']),('private','draft',False))
            evidence = store.rows('SELECT * FROM evidence')
            self.assertTrue(evidence)
            self.assertTrue(all(e['id'].startswith('ev_local_') for e in evidence))
            self.assertTrue(all(e['path']=='resume.md' and e['start_line']>0 for e in evidence))
            before = len(store.rows('SELECT * FROM versions'))
            again = import_archive(store, root, 'resume.md', settings)
            self.assertFalse(again['created'])
            self.assertEqual(before, len(store.rows('SELECT * FROM versions')))
            profile = store.list(['profile'],public=False)[0]
            store.transition(profile['id'],'approved')
            import_archive(store, root, 'resume.md', settings)
            self.assertEqual(store.get(profile['id'],False)['status'],'approved')
            with self.assertRaises(ValueError):
                import_archive(store, root, '../resume.md', settings)
            with self.assertRaises(ValueError):
                import_archive(store, root, 'escape.md', settings)

    def test_patents_merge_publication_variants(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)/'source';root.mkdir()
            (root/'resume.md').write_text('# 用户\n')
            (root/'专利列表.txt').write_text('1\tCN111A\n缓存方法\t申请人\t用户\t2024-01-01\t2024-06-01\t审查中\n2\tCN111B\n缓存方法\t申请人\t用户\t2024-01-01\t2025-01-01\t已授权\n')
            store = Store(Path(directory)/'db')
            import_archive(store, root, 'resume.md', Settings(provider='mock'))
            patents = store.list(['patent'],public=False)
            self.assertEqual(len(patents),1)
            self.assertIn('已授权',patents[0]['body'])
            self.assertNotIn('CN111',patents[0]['body'])
            self.assertEqual(store.list(['patent']),[])

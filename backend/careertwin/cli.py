import argparse
import getpass
import os
import sqlite3
from pathlib import Path
from .config import Settings
from .db import Store
from .security import password_hash


def main():
    parser=argparse.ArgumentParser(description='CareerTwin local administration')
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('init-admin')
    prune=sub.add_parser('prune');prune.add_argument('--days',type=int,default=30)
    backup=sub.add_parser('backup');backup.add_argument('path')
    restore=sub.add_parser('restore');restore.add_argument('path')
    args=parser.parse_args();settings=Settings()
    if args.action=='init-admin':
        store=Store(settings.data_dir)
        if store.rows('SELECT id FROM admins'):
            raise SystemExit('管理员已存在。重置密码需在停机维护时由数据库所有者操作。')
        password=os.getenv('ADMIN_PASSWORD') or getpass.getpass('New admin password (12+ characters): ')
        store.execute('INSERT INTO admins VALUES(1,?)',(password_hash(password),))
        print('管理员已初始化；未记录明文密码。')
    elif args.action=='prune':
        if not 1<=args.days<=3650: raise SystemExit('days 必须在 1..3650 之间')
        store=Store(settings.data_dir)
        with store.connect() as db:
            cutoff=f'-{args.days} days'
            db.execute("DELETE FROM chat_sessions WHERE created_at<datetime('now',?)",(cutoff,))
            db.execute("DELETE FROM jd_reports WHERE created_at<datetime('now',?)",(cutoff,))
            db.execute("DELETE FROM admin_sessions WHERE expires<unixepoch()")
        print('已清理过期访客会话和 JD 报告；职业档案及版本保留。')
    elif args.action=='backup':
        store=Store(settings.data_dir)
        target=Path(args.path).resolve()
        if target==store.path.resolve() or target.exists(): raise SystemExit('备份目标已存在或指向在线数据库')
        target.parent.mkdir(parents=True,exist_ok=True)
        with store.connect() as source,sqlite3.connect(target) as dest: source.backup(dest)
        target.chmod(0o600)
        print('SQLite consistent backup created:',target)
    elif args.action=='restore':
        # Operator must stop API process first, as documented.
        source=Path(args.path).resolve();target=settings.data_dir/'careertwin.sqlite3'
        if not source.is_file() or source==target.resolve(): raise SystemExit('备份文件无效')
        with sqlite3.connect(f'file:{source}?mode=ro',uri=True) as check:
            if check.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise SystemExit('备份完整性检查失败')
            if not check.execute("SELECT 1 FROM sqlite_master WHERE name='records'").fetchone(): raise SystemExit('不是 CareerTwin 数据库')
            settings.data_dir.mkdir(parents=True,exist_ok=True)
            for suffix in ('-wal','-shm'):
                Path(str(target)+suffix).unlink(missing_ok=True)
            with sqlite3.connect(target) as dest: check.backup(dest)
        target.chmod(0o600)
        print('已恢复。重启前请确认数据目录权限。')


if __name__=='__main__':main()

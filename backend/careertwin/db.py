import json
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path

KINDS = {'profile', 'experience', 'work_project', 'personal_project', 'source_document', 'skill', 'patent', 'certificate', 'resume'}
PUBLIC = "status='published' AND visibility='public'"


def canonical_skill(label):
    compact = re.sub(r'[\s._-]+', '', label.casefold())
    return {'py':'python','python3':'python','vue3':'vue','sqlite3':'sqlite','js':'javascript','ts':'typescript'}.get(compact, compact)


def uid(prefix='r'):
    return f'{prefix}_{uuid.uuid4().hex[:20]}'


def tokenize(text):
    # Chinese uni/bigrams make FTS5 useful without an external service.
    words = re.findall(r'[a-zA-Z0-9_+#.]+', text.lower())
    for run in re.findall(r'[\u3400-\u9fff]+', text):
        words.extend(run)
        words.extend(run[i:i+2] for i in range(len(run)-1))
    return ' '.join(words)


class Store:
    def __init__(self, directory):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = self.root / 'careertwin.sqlite3'
        self.path.touch(mode=0o600,exist_ok=True)
        self.path.chmod(0o600)
        self.write_lock = threading.RLock()
        with self.connect() as db:
            db.executescript(Path(__file__).with_name('schema.sql').read_text())

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA busy_timeout=10000')
        try:
            with db:
                yield db
        finally:
            db.close()

    def rows(self, sql, params=()):
        with self.connect() as db:
            return [dict(r) for r in db.execute(sql, params)]

    def execute(self, sql, params=()):
        with self.write_lock, self.connect() as db:
            db.execute(sql, params)

    @staticmethod
    def decode(row):
        out = dict(row)
        out['data'] = json.loads(out['data'])
        out['demo'] = bool(out['demo'])
        return out

    def list(self, kinds=None, public=True):
        where, args = [PUBLIC if public else '1=1'], []
        if kinds:
            where.append('kind IN (' + ','.join('?' for _ in kinds) + ')')
            args.extend(kinds)
        rows = [self.decode(r) for r in self.rows('SELECT * FROM records WHERE ' + ' AND '.join(where) + ' ORDER BY id', args)]
        return [self.public_shape(r) for r in rows if self.public_ok(r)] if public else rows

    def get(self, record_id, public=True):
        rows = self.rows('SELECT * FROM records WHERE id=?' + (' AND ' + PUBLIC if public else ''), (record_id,))
        if not rows:
            raise ValueError('记录不存在或未发布')
        row = self.decode(rows[0])
        if public and not self.public_ok(row):
            raise ValueError('记录不存在或未发布')
        return self.public_shape(row) if public else row

    def public_ok(self, row, seen=None):
        seen = set(seen or ())
        if row['id'] in seen:
            return False
        seen.add(row['id'])
        data = row['data']
        if data.get('code'):
            repos = self.rows('SELECT public_code FROM github_repositories WHERE id=?', (data.get('repository_id'),))
            if not repos or not repos[0]['public_code']:
                return False
        for ev_id in data.get('evidence_ids', []):
            parents = self.rows("SELECT r.* FROM evidence e JOIN records r ON r.id=e.record_id WHERE e.id=? AND e.status='published' AND e.visibility='public' AND r.status='published' AND r.visibility='public'", (ev_id,))
            if not parents:
                return False
            if parents[0]['id'] != row['id'] and not self.public_ok(self.decode(parents[0]), seen):
                return False
        return True

    @staticmethod
    def public_shape(row):
        if row['kind'] in ('patent','certificate'):
            row = dict(row)
            row['data'] = {k:v for k,v in row['data'].items() if k in ('date','status','issuer','verification_url','skills','type','description')}
        return row

    def save(self, *, kind, title, body, data=None, id=None, visibility='private', status='draft', demo=False):
        if kind not in KINDS or visibility not in ('private','public') or status not in ('draft','approved','published'):
            raise ValueError('Invalid record attributes')
        if status == 'published':
            ids = (data or {}).get('evidence_ids', [])
            if not isinstance(ids,list) or not all(isinstance(x,str) for x in ids):
                raise ValueError('evidence_ids 必须为 ID 数组')
            if ids and set(ids) != {e['id'] for e in self.evidence(ids)}:
                raise ValueError('发布引用必须指向已公开证据')
        record_id = id or uid()
        with self.write_lock, self.connect() as db:
            old = db.execute('SELECT * FROM records WHERE id=?', (record_id,)).fetchone()
            if old and old['status'] == 'published' and status == 'draft':
                # Do not replace a live version with a silent edit; unpublish explicitly.
                raise ValueError('请先撤回已发布记录，再编辑草稿')
            revision = old['revision'] + 1 if old else 1
            row = dict(id=record_id, kind=kind, title=title, body=body, data=json.dumps(data or {}, ensure_ascii=False),
                       visibility=visibility, status=status, demo=int(demo), revision=revision)
            if status == 'published':
                for ev_id in (data or {}).get('evidence_ids', []):
                    ev = db.execute("SELECT e.id FROM evidence e JOIN records r ON r.id=e.record_id WHERE e.id=? AND e.status='published' AND e.visibility='public' AND r.status='published' AND r.visibility='public'", (ev_id,)).fetchone()
                    if not ev:
                        raise ValueError('发布引用必须指向已公开证据')
            db.execute('INSERT OR REPLACE INTO records(id,kind,title,body,data,visibility,status,demo,revision) VALUES(:id,:kind,:title,:body,:data,:visibility,:status,:demo,:revision)', row)
            db.execute('INSERT INTO versions(record_id,revision,snapshot) VALUES(?,?,?)', (record_id, revision, json.dumps(row, ensure_ascii=False)))
            db.execute('DELETE FROM records_fts WHERE id=?', (record_id,))
            db.execute('INSERT INTO records_fts(id,tokens) VALUES(?,?)', (record_id, tokenize(title + ' ' + body)))
        return self.get(record_id, False)

    def transition(self, record_id, status):
        row = self.get(record_id, False)
        allowed = {'draft': {'approved'}, 'approved': {'published', 'draft'}, 'published': {'approved'}}
        if status not in allowed[row['status']]:
            raise ValueError('需依次草稿→审核→发布；已发布记录可撤回至审核')
        row.update(status=status)
        row.pop('updated_at', None)
        row.pop('revision')
        return self.save(**row)

    def publish(self, record_id, visibility):
        """Explicit publication scope; preserves review and validates public evidence."""
        if visibility not in ('public', 'private'):
            raise ValueError('Invalid publication visibility')
        row = self.get(record_id, False)
        if row['status'] not in ('approved', 'published'):
            raise ValueError('需先审核通过，再选择公开发布或私有归档')
        row.update(status='published', visibility=visibility)
        row.pop('updated_at', None)
        row.pop('revision')
        return self.save(**row)

    def rollback(self, record_id, revision):
        versions = self.rows('SELECT snapshot FROM versions WHERE record_id=? AND revision=?', (record_id, revision))
        if not versions:
            raise ValueError('版本不存在')
        current = self.get(record_id, False)
        if current['status'] == 'published':
            raise ValueError('先撤回再回退；历史版本恢复为草稿并重新审核')
        row = json.loads(versions[0]['snapshot'])
        row.pop('revision')
        row['data'] = json.loads(row['data'])
        row['status'] = 'draft'
        return self.save(**row)

    def evidence(self, ids=None):
        sql = "SELECT e.* FROM evidence e JOIN records r ON r.id=e.record_id WHERE e.status='published' AND e.visibility='public' AND r.status='published' AND r.visibility='public'"
        args = []
        if ids is not None:
            if not ids:
                return []
            sql += ' AND e.id IN (' + ','.join('?' for _ in ids) + ')'
            args = ids
        rows = self.rows(sql + ' ORDER BY e.id LIMIT 100', args)
        allowed = {r['id'] for r in self.list()}
        return [e for e in rows if e['record_id'] in allowed]

    def add_evidence(self, record_id, excerpt, location, *, id=None, source_type='document', commit_sha=None,
                     path=None, start_line=None, end_line=None, visibility='private', status='draft'):
        if status not in ('draft','approved','published') or visibility not in ('private','public'):
            raise ValueError('Invalid evidence scope')
        ev_id = id or uid('ev')
        self.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                     (ev_id,record_id,source_type,excerpt,location,commit_sha,path,start_line,end_line,visibility,status))
        return ev_id

    def search(self, query, limit=12):
        terms = list(dict.fromkeys(tokenize(query).split()))[:30]
        if not terms:
            return []
        expression = ' OR '.join('"' + t.replace('"', '') + '"' for t in terms)
        rows = self.rows("SELECT r.* FROM records_fts f JOIN records r ON r.id=f.id WHERE records_fts MATCH ? AND r.status='published' AND r.visibility='public' ORDER BY bm25(records_fts) LIMIT ?", (expression, min(limit, 20)))
        return [self.public_shape(self.decode(r)) for r in rows if self.public_ok(self.decode(r))]

    def resume(self):
        # Complete structured archive, never Top-K search.
        records = self.list(['profile','experience','work_project','personal_project','skill','patent','certificate'])
        return {'records': sorted(records, key=lambda r: r['data'].get('start',''), reverse=True), 'demo': any(r['demo'] for r in records)}

    def graph(self, node_id=None, depth=2):
        nodes = self.rows("SELECT n.* FROM knowledge_nodes n JOIN records r ON r.id=n.record_id WHERE n.status='published' AND n.visibility='public' AND r.status='published' AND r.visibility='public'")
        authorized_records = {r['id'] for r in self.list()}
        nodes = [n for n in nodes if n['record_id'] in authorized_records]
        visible = {n['id'] for n in nodes}
        evs = {e['id'] for e in self.evidence()}
        edges = [e for e in self.rows("SELECT * FROM knowledge_edges WHERE status='published' AND visibility='public'") if e['source'] in visible and e['target'] in visible and e['evidence_id'] in evs]
        if node_id:
            if node_id not in visible:
                raise ValueError('节点不存在或未发布')
            # Recursive CTE only traverses already authorized edges.
            with self.connect() as db:
                db.execute('CREATE TEMP TABLE scoped_edges(source TEXT,target TEXT)')
                db.executemany('INSERT INTO scoped_edges VALUES(?,?)', [(e['source'],e['target']) for e in edges])
                visible = {r[0] for r in db.execute('WITH RECURSIVE walk(id,depth) AS (SELECT ?,0 UNION SELECT CASE WHEN e.source=w.id THEN e.target ELSE e.source END,w.depth+1 FROM walk w JOIN scoped_edges e ON e.source=w.id OR e.target=w.id WHERE w.depth<?) SELECT DISTINCT id FROM walk', (node_id,min(max(depth,0),3)))}
        return {'nodes':[n for n in nodes if n['id'] in visible], 'edges':[e for e in edges if e['source'] in visible and e['target'] in visible]}

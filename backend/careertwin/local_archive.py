"""Offline, repeatable intake of an administrator-owned career archive.

Never publishes, calls a model, executes source files, or overwrites reviewed data.
"""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .config import Settings
from .db import Store, canonical_skill
from .imports import import_document


def stable_id(kind, key):
    prefix = 'ev_local_' if kind == 'evidence' else 'local_' + kind + '_'
    return prefix + hashlib.sha256(key.encode()).hexdigest()[:20]


def import_archive(store, root, resume_relative, settings):
    root = Path(root).resolve(strict=True)
    relative = Path(resume_relative)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('简历必须使用材料目录内的相对路径')
    resume_path = root / relative
    if resume_path.is_symlink() or not resume_path.resolve().is_relative_to(root):
        raise ValueError('简历路径越界')
    report = {'created': Counter(), 'unchanged': 0, 'skipped': [], 'errors': [], 'record_ids': []}
    sources = {}

    def save(kind, key, title, body, data):
        rid = stable_id(kind, key)
        if store.rows('SELECT id FROM records WHERE id=?', (rid,)):
            report['unchanged'] += 1
            return store.get(rid, False)
        row = store.save(id=rid, kind=kind, title=title, body=body, data=data)
        report['created'][kind] += 1
        report['record_ids'].append(rid)
        return row

    # Parse before writing. A new content hash produces a new source draft, while
    # existing structured/reviewed facts are preserved for manual reconciliation.
    for path in sorted(root.rglob('*')):
        rel = str(path.relative_to(root))
        if path.is_symlink():
            report['skipped'].append({'path': rel, 'reason': '不跟随符号链接'})
            continue
        if not path.is_file():
            continue
        if not path.resolve().is_relative_to(root) or any(p.startswith('.') for p in path.relative_to(root).parts):
            report['skipped'].append({'path': rel, 'reason': '隐藏或越界路径'})
            continue
        if path.suffix.lower() not in ('.txt', '.md', '.pdf', '.docx'):
            report['skipped'].append({'path': rel, 'reason': '不支持的格式；图片不做 OCR'})
            continue
        if path.stat().st_size > settings.max_upload:
            report['errors'].append({'path': rel, 'reason': '超过上传大小限制'})
            continue
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        rid = stable_id('source_document', rel + ':' + digest)
        if store.rows('SELECT id FROM records WHERE id=?', (rid,)):
            row = store.get(rid, False)
            report['unchanged'] += 1
        else:
            # Existing resource-limited parser; rename generated ID to stable intake ID.
            try:
                parsed = import_document_text(path.name, content, settings)
            except ValueError:
                report['errors'].append({'path': rel, 'reason': '解析失败或资源超限'})
                continue
            row = save('source_document', rel + ':' + digest, path.name, parsed,
                       {'source_path': rel, 'sha256': digest, 'confirmed': False,
                        'allow_external': False, 'extraction': '离线文本提取；私有草稿'})
        sources[rel] = row
    if str(relative) not in sources:
        raise ValueError('指定 Markdown 简历未成功解析')
    resume = sources[str(relative)]
    lines = resume['body'].splitlines()

    def fact(kind, key, title, body, start, end, data=None):
        location = f'{relative}:L{start}-L{end}'
        metadata = {'source_document_id': resume['id'], 'source_location': location,
                    'confirmed': False, 'review_note': '从所提供简历摘录，未经外部核验；需人工审核'}
        metadata.update(data or {})
        row = save(kind, key, title, body.strip(), metadata)
        eid = stable_id('evidence', row['id'])
        if not store.rows('SELECT id FROM evidence WHERE id=?', (eid,)):
            store.add_evidence(row['id'], body.strip(), location, id=eid,
                               path=str(relative), start_line=start, end_line=end)
        return row

    name = next((line[2:].strip() for line in lines if line.startswith('# ')), '待确认姓名')
    advantage = next((i for i, line in enumerate(lines) if line == '## 个人优势'), None)
    if advantage is not None:
        end = next((i for i in range(advantage+1, len(lines)) if lines[i].startswith('## ')), len(lines))
        fact('profile', 'profile', name, '\n'.join(lines[advantage+1:end]), advantage+2, end,
             {'role': lines[2].strip() if len(lines)>2 else '', 'tagline': '不止于简历，更完整地认识我。'})

    sections = list(re.finditer(r'^### (.+)$', resume['body'], re.M))
    for i, match in enumerate(sections):
        title = match.group(1).strip()
        stop = sections[i+1].start() if i+1<len(sections) else len(resume['body'])
        raw = resume['body'][match.end():stop]
        raw = re.split(r'^## ', raw, maxsplit=1, flags=re.M)[0]
        first = resume['body'][:match.start()].count('\n')+1
        dates = re.search(r'(\d{4}(?:\.\d{2})?)—(至今|\d{4}(?:\.\d{2})?)', title)
        clean = re.split(r'\s{2,}', title)[0]
        company = any(word in clean for word in ('公司', '集团'))
        fact('experience' if company else 'work_project', clean, clean, raw,
             first+1, first+raw.count('\n'),
             {'start': dates[1].replace('.', '-') if dates else '',
              'end': dates[2].replace('.', '-') if dates else '',
              'implementation': '来源材料记载，待审核'})

    # Individual projects and skill categories are direct excerpts, not AI inference.
    for i, line in enumerate(lines):
        personal = re.match(r'^([^：]+)：(https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\s*$', line)
        if personal:
            end = next((j for j in range(i+1,len(lines)) if lines[j].strip()), i+1)
            fact('personal_project', personal[1], personal[1], lines[end], i+1, end+1,
                 {'github_url': personal[2], 'implementation': '仅按现有简历录入；未同步代码或核验 commit'})
        category = re.match(r'^(开发语言|云原生|存储与系统|AI 基础设施)：(.+)$', line)
        if category:
            for item in re.split(r'[、；，。]', category[2]):
                item = item.strip()
                if not item or len(item)>28 or '经验' in item:
                    continue
                fact('skill', canonical_skill(item), item, line, i+1, i+1,
                     {'domain': category[1], 'aliases': [], 'proficiency': '未评定'})
        if '认证' in line and '2026.10—2028.10' in line:
            for item in line.split('；'):
                if '认证' in item:
                    title = item.split('，')[0].strip()
                    fact('certificate', title, title, item, i+1, i+1,
                         {'date':'2026-10', 'status':'简历记载有效期至2028-10，未核验', 'issuer':'天翼云'})

    # Patent A/B and PCT/CN entries with identical titles represent one invention.
    for rel, source in sources.items():
        if not rel.endswith('专利列表.txt'):
            continue
        entries = {}
        for m in re.finditer(r'^\d+\t([^\n]+)\n([^\n]+)', source['body'], re.M):
            fields = m[2].split('\t')
            if len(fields)!=6:
                continue
            title, applicant, inventor, applied, published, state = (value.strip() for value in fields)
            entries[title] = (m, applicant, inventor, applied, published, state)
        for title, (m, applicant, inventor, applied, published, state) in entries.items():
            first = source['body'][:m.start()].count('\n')+1
            row = save('patent', title, title,
                       f'{title}；材料记载状态：{state}。第一发明人：{inventor}。未经外部法律状态核验。',
                       {'source_document_id':source['id'], 'source_location':f'{rel}:L{first}',
                        'date':applied, 'status':state+'（材料记载，未外部核验）', 'issuer':applicant,
                        'confirmed':False, 'first_inventor':inventor})
            eid = stable_id('evidence', row['id'])
            if not store.rows('SELECT id FROM evidence WHERE id=?', (eid,)):
                # Exclude public application numbers from curated excerpts as well.
                store.add_evidence(row['id'], row['body'], f'{rel}:L{first+1}', id=eid,
                                   path=rel, start_line=first+1, end_line=first+1)
        proposal = re.search(r'一种基于SPDK[^\n\t]+方法', source['body'])
        if proposal:
            save('patent', proposal[0], proposal[0], '材料记载：提案内部审批通过、撰写中；不属于已申请或已授权专利。',
                 {'source_document_id':source['id'], 'confirmed':False, 'status':'内部提案，撰写中'})
    report['created'] = dict(report['created'])
    return report


def import_document_text(filename, content, settings):
    # Reuse the subprocess parser without creating a random duplicate source record.
    class Capture:
        def save(self, **kwargs):
            return kwargs['body']
    return import_document(Capture(), filename, content, settings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_root')
    parser.add_argument('--resume', required=True, help='relative Markdown resume path')
    args = parser.parse_args()
    settings = Settings()
    store = Store(settings.data_dir)
    report = import_archive(store, args.source_root, args.resume, settings)
    store.execute('INSERT INTO import_jobs(id,kind,status,result) VALUES(?,?,?,?)',
                  (stable_id('job', __import__('uuid').uuid4().hex), 'local_archive',
                   'partial' if report['errors'] else 'completed', json.dumps(report, ensure_ascii=False)))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

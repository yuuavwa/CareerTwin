"""Bounded read-only GitHub API access. No clone, shell or repository execution."""
import base64
import hashlib
import json
import re
from urllib.parse import quote
from pathlib import PurePosixPath
from .db import uid

SLUG = re.compile(r'^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$')
EXTENSIONS = {'.py','.go','.rs','.ts','.js','.vue','.md','.toml','.json','.txt','.yaml','.yml','.sql','.html','.css'}
EXCLUDE = {'node_modules','vendor','.git','dist','build','target','venv','.venv','__pycache__','coverage','.aws','.ssh','.github'}
SECRET = re.compile(r'(?im)(BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY|(?:api[_-]?key|password|secret|token)\s*[:=]\s*[\"\x27]?[A-Za-z0-9_./+=-]{8,}|gh[pousr]_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,})')


def validate_slug(slug):
    if not SLUG.fullmatch(slug) or any(part in ('.','..') or part.endswith('.git') for part in slug.split('/')):
        raise ValueError('仅接受 owner/repository；不接受 URL、IP、路径或 .git 后缀')
    return slug


def safe_path(path):
    if not path or len(path)>240 or '\\' in path or '\x00' in path:
        return False
    p=PurePosixPath(path)
    if p.is_absolute() or '..' in p.parts or any(part.startswith('.') or part in EXCLUDE for part in p.parts):
        return False
    if p.suffix.lower() not in EXTENSIONS:
        return False
    lower=p.name.lower()
    return not any(x in lower for x in ('secret','credential','token','lock','password','.min.','config.local','private','id_rsa'))


def analyze_snapshot(store, repo, commit, files, settings):
    """files: already bounded, decoded text only. Deterministic static analysis."""
    if not re.fullmatch('[a-fA-F0-9]{40}',commit):
        raise ValueError('无效 commit SHA')
    if len(files)>settings.max_files or sum(len(v.encode()) for v in files.values())>settings.max_repo_bytes:
        raise ValueError('仓库分析超过资源限制')
    previous=json.loads(repo['hashes'])
    hashes={}
    changed=[]
    removed=[]
    for path,text in sorted(files.items()):
        if not safe_path(path) or '\x00' in text or SECRET.search(text):
            continue
        digest=hashlib.sha256(text.encode()).hexdigest()
        hashes[path]=digest
        if previous.get(path)==digest:
            continue
        excerpt='\n'.join(text.splitlines()[:settings.max_lines])[:20000]
        record_id='code_'+hashlib.sha256((repo['id']+path+digest).encode()).hexdigest()[:24]
        # New commit does not overwrite a published record; incremental drafts require review.
        if not store.rows('SELECT id FROM records WHERE id=?',(record_id,)):
            store.save(id=record_id,kind='source_document',title=path,body=excerpt,
                       data={'repository_id':repo['id'],'github_slug':repo['slug'],'commit_sha':commit,'path':path,'file_hash':digest,'code':True},
                       visibility='public' if repo['public_code'] else 'private')
            store.add_evidence(record_id,excerpt[:1000],f'{path}:1-{min(len(text.splitlines()),settings.max_lines)}',
                               source_type='github',commit_sha=commit,path=path,start_line=1,end_line=min(len(text.splitlines()),settings.max_lines))
        changed.append(path)
    # Revocations happen immediately. Never leave removed/changed code searchable at an old version.
    for path in set(previous)-set(hashes) | {p for p in hashes if p in previous and hashes[p]!=previous[p]}:
        for row in store.list(['source_document'],public=False):
            if row['data'].get('repository_id')==repo['id'] and row['data'].get('path')==path and row['data'].get('file_hash')!=hashes.get(path):
                if row['status']=='published': store.transition(row['id'],'approved')
        if path not in hashes: removed.append(path)
    result={'mode':'static','notice':'静态文件分析，仅提出候选技术；依赖不证明个人熟练度，贡献需本人确认',
            'commit_sha':commit,'changed':changed,'removed':sorted(removed),'unchanged':len(hashes)-len(changed),
            'file_count':len(hashes),'tree':sorted(hashes),'personal_contribution':'无法确认，请管理员补充可核查证据'}
    analysis_id=uid('analysis')
    with store.write_lock, store.connect() as db:
        db.execute('INSERT INTO github_analyses(id,repository_id,commit_sha,result) VALUES(?,?,?,?)',(analysis_id,repo['id'],commit,json.dumps(result,ensure_ascii=False)))
        db.execute('UPDATE github_repositories SET last_commit=?,hashes=? WHERE id=?',(commit,json.dumps(hashes),repo['id']))
    return result


async def fetch_snapshot(repo, settings, token=''):
    import httpx
    slug=validate_slug(repo['slug'])
    headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
    if token: headers['Authorization']='Bearer '+token
    async with httpx.AsyncClient(base_url='https://api.github.com',headers=headers,timeout=20,follow_redirects=False,trust_env=False) as client:
        async def get(path,cap=2*1024*1024):
            async with client.stream('GET',path) as response:
                response.raise_for_status()
                chunks=bytearray()
                async for chunk in response.aiter_bytes():
                    chunks.extend(chunk)
                    if len(chunks)>cap: raise ValueError('GitHub 响应超过大小限制')
            return json.loads(chunks)
        meta=await get(f'/repos/{slug}')
        branch=quote(meta['default_branch'],safe='')
        head=await get(f'/repos/{slug}/commits/{branch}')
        commit=head['sha']
        if not re.fullmatch('[a-fA-F0-9]{40}',commit): raise ValueError('Invalid commit SHA')
        tree=await get(f'/repos/{slug}/git/trees/{commit}?recursive=1')
        if tree.get('truncated'): raise ValueError('仓库文件树过大，拒绝不完整分析')
        selected=[x for x in tree['tree'] if x['type']=='blob' and x.get('mode')=='100644' and safe_path(x['path']) and x.get('size',0)<=65536]
        if len(selected)>settings.max_files or sum(x.get('size',0) for x in selected)>settings.max_repo_bytes:
            raise ValueError('仓库超过文件数/体积限制；请配置较小的授权仓库')
        files={}
        for entry in selected:
            if not re.fullmatch('[a-fA-F0-9]{40}',entry['sha']): raise ValueError('Invalid blob SHA')
            blob=await get(f'/repos/{slug}/git/blobs/{entry["sha"]}',100000)
            try: files[entry['path']]=base64.b64decode(blob['content'],validate=False).decode('utf-8')
            except (UnicodeError,ValueError): continue
        return commit,files

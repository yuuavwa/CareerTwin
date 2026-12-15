"""Publish an owner-authorized Markdown resume without exposing source documents.

Explicit CLI action, never called automatically on import or service startup.
"""
import argparse
import json
import re
from collections import Counter
from .config import Settings
from .db import Store, canonical_skill
from .imports import publish_resume
from .local_archive import stable_id


def plan_resume(text):
    lines = text.splitlines()
    name = next(line[2:].strip() for line in lines if line.startswith('# '))
    entries = []

    def add(kind, key, title, body, start_line, end_line, **data):
        entries.append(dict(id=stable_id(kind,key),kind=kind,title=title,body=body.strip(),
                            data=data,start_line=start_line,end_line=end_line))

    advantages = lines.index('## 个人优势')
    end = next(i for i in range(advantages+1,len(lines)) if lines[i].startswith('## '))
    education = next((l for l in lines if '大学' in l and '本科' in l), '')
    github = re.search(r'GitHub：(https://github\.com/[\w.-]+)',text)
    add('profile','profile',name,'\n'.join(lines[advantages+1:end]),advantages+2,end,
        role=lines[2].strip(),tagline='不止于简历，更完整地认识我。',education=education,
        github_url=github[1] if github else '',career_start='2013-07')
    sections = list(re.finditer(r'^### (.+)$',text,re.M))
    for i,m in enumerate(sections):
        heading = m[1].strip()
        title = re.split(r'\s{2,}',heading)[0]
        endpos = sections[i+1].start() if i+1<len(sections) else len(text)
        raw = re.split(r'^## ',text[m.end():endpos],maxsplit=1,flags=re.M)[0].strip()
        # Configuration platform is an independent company project, not AI work.
        raw = re.split(r'^其他：',raw,maxsplit=1,flags=re.M)[0].strip()
        dates = re.search(r'(\d{4}(?:\.\d{2})?)—(至今|\d{4}(?:\.\d{2})?)',heading)
        first = text[:text.find(raw,m.end(),endpos)].count('\n')+1
        kind = 'experience' if any(w in title for w in ('公司','集团')) else 'work_project'
        data = {'start':dates[1].replace('.','-') if dates else '',
                'end':dates[2].replace('.','-') if dates else ''}
        if kind=='work_project':
            data.update(organization=next(e['title'] for e in entries if e['kind']=='experience'),
                        implementation='简历所载研发与实践',summary=raw.split('\n\n')[0].lstrip('- '))
        add(kind,title,title,raw,first,first+raw.count('\n'),**data)
    # Direct technology mentions only; never infer ownership from dependencies.
    vocabulary = ['Go','Python','C','Linux','Kubernetes','CSI','FUSE','JuiceFS','Ceph','RBD',
                  'S3','NVMe-oF','iSCSI','Helm','Docker','WebSocket','QEMU','KubeVirt',
                  'gRPC','AIBrix','Milvus','MCP','Kata','runc','YOLOv5','ChatGPT']
    for i,line in enumerate(lines):
        project = re.match(r'^([^：]+)：(https://github\.com/[\w.-]+/[\w.-]+)\s*$',line)
        if project:
            j = next(j for j in range(i+1,len(lines)) if lines[j].strip())
            add('personal_project',project[1],project[1],lines[j],i+1,j+1,
                github_url=project[2],implementation='个人 GitHub 项目 · 简历记录',
                summary=lines[j],code_verification='本次未同步代码或核验 commit')
        if line.startswith('其他：') and '配置平台' in line:
            add('work_project','配置平台','配置平台',line.removeprefix('其他：'),i+1,i+1,
                start='2022',end='',organization=next(e['title'] for e in entries if e['kind']=='experience'),
                implementation='简历记载已投入生产使用',summary=line.removeprefix('其他：'))
        category = re.match(r'^(开发语言|云原生|存储与系统|AI 基础设施)：(.+)$',line)
        if category:
            for skill in re.split(r'[、；，。]',category[2]):
                skill=skill.strip()
                if skill and len(skill)<=28 and '经验' not in skill:
                    add('skill',canonical_skill(skill),skill,line,i+1,i+1,
                        domain=category[1],aliases=[],proficiency='不作自动熟练度评级')
        if '认证' in line and re.search(r'\d{4}\.\d{2}—\d{4}\.\d{2}',line):
            for item in line.split('；'):
                if '认证' not in item:continue
                title=item.split('，')[0].strip()
                date=re.search(r'(\d{4}\.\d{2})—(\d{4}\.\d{2})',item)
                add('certificate',title,title,item,i+1,i+1,type='certification',issuer='天翼云',
                    date=date[1].replace('.','-') if date else '',
                    status='材料记载有效期至'+date[2].replace('.','-') if date else '材料记载',
                    description='按最新简历发布，未进行证书图片识别或外部核验。')
        if '曾获' in line:
            award_text=line.split('曾获',1)[1].split('等')[0]
            award_text=re.sub(r'奖项[。；]*$','',award_text)
            issuer='网宿科技' if '网宿' in award_text else ''
            for award in re.split(r'[、及]',award_text.replace('网宿','')):
                award=award.strip(' 。；')
                if award:
                    add('certificate','award:'+award,award,f'最新简历记载：曾获{issuer}{award}。未提供获奖日期。',
                        i+1,i+1,type='award',issuer=issuer,date='',status='简历记载',
                        description='未提供证书扫描件或公开验证链接。')
        if 'CET-6' in line:
            add('certificate','language:CET-6','英语 CET-6','最新简历记载：英语 CET-6；未提供考试日期或成绩。',
                i+1,i+1,type='language',date='',issuer='',status='简历记载')
    for entry in entries:
        if entry['kind'] in ('work_project','personal_project'):
            entry['data']['stack']=[word for word in vocabulary if re.search(
                r'(?<![A-Za-z0-9])'+re.escape(word)+r'(?![A-Za-z0-9])',entry['body'],re.I)]
    return entries


def publish_source(store, source_id):
    source=store.get(source_id,False)
    if source['kind']!='source_document' or not source['title'].endswith('.md'):
        raise ValueError('必须指定最新 Markdown 简历来源')
    entries=plan_resume(source['body'])
    name=next(e['title'] for e in entries if e['kind']=='profile')
    patent_start=next(i+1 for i,l in enumerate(source['body'].splitlines()) if l.startswith('第一发明人已授权'))
    granted=set(re.findall(r'《([^》]+)》',source['body']))
    # Patent details come from the previously imported private text list; retain
    # only the first-inventor items described in the latest resume, plus proposal.
    for row in store.list(['patent'],public=False):
        data=row['data']
        if (row['title'] in granted or
            data.get('first_inventor')==name and '审查中' in data.get('status','') or
            'SPDK' in row['title'] and 'SPDK' in source['body']):
            data=dict(data)
            data['type']='proposal' if 'SPDK' in row['title'] else 'patent'
            data['description']='第一发明人；以提供的材料为准，未外部核验最新法律状态。' if data['type']=='patent' else '内部审批通过、撰写中，不计为已授权专利。'
            entries.append(dict(id=row['id'],kind='patent',title=row['title'],body=row['body'],data=data,
                                start_line=patent_start,end_line=patent_start+2))
    # Validate complete plan before any publication.
    if not granted or not any(e['kind']=='work_project' for e in entries) or not any(e['kind']=='personal_project' for e in entries):
        raise ValueError('简历缺少公司项目、个人项目或专利栏目，拒绝不完整发布')
    desired={e['id'] for e in entries}
    def save_row(row):
        row=dict(row);row.pop('updated_at',None);row.pop('revision',None)
        return store.save(**row)
    # Retire demo and outdated imported summaries reversibly, preserving originals.
    for row in store.list(public=False):
        if row['kind']=='source_document':continue
        if row['demo'] or row['id'].startswith('local_') and row['id'] not in desired:
            if row['status']=='published':store.publish(row['id'],'private')
    summary=Counter()
    for entry in entries:
        entry=dict(entry)
        first=entry.pop('start_line');last=entry.pop('end_line')
        data=entry['data']
        location=f"{source['data'].get('source_path',source['title'])}:L{first}-L{last}"
        evidence_path=source['data'].get('source_path',source['title'])
        if entry['kind']=='patent' and data.get('source_location'):
            location=data['source_location']
            evidence_path=location.split(':L')[0]
            match=re.search(r':L(\d+)',location)
            first=int(match[1]) if match else None
            last=first
        data.update(source_document_id=data.get('source_document_id',source_id) if entry['kind']=='patent' else source_id,
                    source_location=location,publication_resume_id=source_id,confirmed=True,
                    publication_basis='本人授权按最新简历直接发布；不代表外部独立核验')
        data.pop('review_note',None);data.pop('evidence_ids',None)
        existing=store.rows('SELECT id FROM records WHERE id=?',(entry['id'],))
        if existing:
            old=store.get(entry['id'],False)
            if old['status']=='published':store.transition(entry['id'],'approved')
            if store.get(entry['id'],False)['status']=='approved':store.transition(entry['id'],'draft')
        row=store.save(**entry,visibility='private',status='draft')
        store.transition(row['id'],'approved');store.publish(row['id'],'public')
        evidence_id=stable_id('evidence',row['id'])
        evidence=store.rows('SELECT id FROM evidence WHERE id=?',(evidence_id,))
        if evidence:
            store.execute("UPDATE evidence SET excerpt=?,location=?,path=?,start_line=?,end_line=?,status='published',visibility='public' WHERE id=?",
                          (row['body'],location,evidence_path,first,last,evidence_id))
        else:
            store.add_evidence(row['id'],row['body'],location,id=evidence_id,
                               path=evidence_path,start_line=first,end_line=last,
                               status='published',visibility='public')
        row=store.get(row['id'],False);row['data']['evidence_ids']=[evidence_id];save_row(row)
        summary[row['kind']]+=1
    # Public graph describes explicitly listed associations, not inferred expertise.
    person=next(e for e in entries if e['kind']=='profile')
    for entry in entries:
        typ='person' if entry['kind']=='profile' else entry['kind']
        node_id='node_'+entry['id']
        canonical=canonical_skill(entry['title'])
        found=store.rows('SELECT id FROM knowledge_nodes WHERE canonical=?',(canonical,))
        if found:
            node_id=found[0]['id']
            store.execute("UPDATE knowledge_nodes SET label=?,type=?,record_id=?,status='published',visibility='public' WHERE id=?",
                          (entry['title'],typ,entry['id'],node_id))
        else:
            store.execute('INSERT INTO knowledge_nodes VALUES(?,?,?,?,?,?,?)',
                          (node_id,entry['title'],canonical,typ,entry['id'],'published','public'))
        if entry['id']!=person['id']:
            edge_id='edge_'+entry['id']
            store.execute('INSERT OR REPLACE INTO knowledge_edges VALUES(?,?,?,?,?,?,?)',
                          (edge_id,'node_'+person['id'],node_id,'relates_to',stable_id('evidence',entry['id']),'published','public'))
    publish_resume(store)
    return dict(summary)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-id',required=True)
    parser.add_argument('--publish',action='store_true',help='explicit owner authorization required')
    args=parser.parse_args()
    if not args.publish:parser.error('必须显式传入 --publish；普通导入不会自动发布')
    print(json.dumps(publish_source(Store(Settings().data_dir),args.source_id),ensure_ascii=False))


if __name__=='__main__':main()

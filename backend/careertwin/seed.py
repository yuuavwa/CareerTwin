"""Fictional records. No fabricated GitHub links, patents or outcome metrics."""
from .db import canonical_skill


def seed(store):
    if store.list(public=False):
        return
    entries = [
        ('profile_demo','profile','林舟 · 演示人物','专注后端系统、数据检索与可解释 AI 应用。这里展示的是虚构职业档案，用于体验 CareerTwin，不能作为真实履历。',{'role':'后端开发工程师','location':'中国 · 远程','tagline':'把系统做简单，把证据讲清楚。'}),
        ('exp_demo','experience','示例科技 · 后端工程师','演示经历：参与知识检索服务的 API 设计、数据库建模与上线维护；无真实公司或业绩证明。',{'start':'2022-01','end':'至今','contribution':'演示：负责接口与数据结构设计'}),
        ('project_twin','personal_project','Career Archive','演示项目：使用 Python、FastAPI、SQLite 和 Vue 构建个人职业资料检索系统。重点是发布审核、来源追溯与低资源部署。',{'stack':['Python','FastAPI','SQLite','Vue 3'],'implementation':'演示档案','motivation':'让简历中的每项能力都能找到依据','features':['结构化职业档案','证据检索','发布审核'],'architecture':['uni-app 页面','FastAPI API','SQLite + FTS5'],'challenge':'公开检索必须同时校验档案与证据权限','contribution':'演示：接口设计与检索实现，未经真实贡献核验','github_url':None}),
        ('project_work','work_project','知识检索服务','演示工作项目：设计中文全文索引与权限过滤；不含任何真实公司内部材料。',{'stack':['Python','SQLite'],'implementation':'演示档案','start':'2023-01','end':'2024-06','contribution':'演示：中文索引方案设计'}),
        ('skill_python','skill','Python','演示材料记录了使用 Python 实现 API 与检索逻辑的实践。',{'aliases':['python','py'],'domain':'后端工程'}),
        ('skill_sqlite','skill','SQLite','演示材料记录了 SQLite 数据建模、WAL 与全文索引的实践。',{'aliases':['sqlite','sqlite3'],'domain':'数据与检索'}),
        ('skill_vue','skill','Vue 3','演示材料记录了 Vue 3 与 TypeScript 页面开发。',{'aliases':['vue','vue3','vue 3'],'domain':'应用工程'}),
    ]
    for rid,kind,title,body,data in entries:
        store.save(id=rid,kind=kind,title=title,body=body,data=data,visibility='public',status='published',demo=True)
    for rid in ('project_twin','project_work','skill_python','skill_sqlite','skill_vue'):
        row = store.get(rid)
        store.add_evidence(rid,row['body'],'演示资料 / '+row['title'],id='ev_'+rid,visibility='public',status='published',source_type='demo')
    for node_id,label,typ,rid in [('person_demo','林舟','person','profile_demo'),('node_python','Python','skill','skill_python'),('node_sqlite','SQLite','skill','skill_sqlite'),('node_vue','Vue 3','skill','skill_vue'),('node_project','Career Archive','personal_project','project_twin'),('node_work','知识检索服务','work_project','project_work')]:
        store.execute('INSERT INTO knowledge_nodes VALUES(?,?,?,?,?,?,?)',(node_id,label,canonical_skill(label),typ,rid,'published','public'))
    for i,(a,b,ev) in enumerate([('person_demo','node_project','ev_project_twin'),('node_project','node_python','ev_skill_python'),('node_project','node_sqlite','ev_skill_sqlite'),('node_project','node_vue','ev_skill_vue'),('node_work','node_python','ev_project_work')]):
        store.execute('INSERT INTO knowledge_edges VALUES(?,?,?,?,?,?,?)',(f'edge_{i}',a,b,'uses',ev,'published','public'))

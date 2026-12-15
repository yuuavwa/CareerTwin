"""Every tool reads the same authorized published view. Arguments are data, not code."""
import json
from .github import safe_path

TOOL_NAMES = ('get_profile','get_resume','list_projects','get_project_detail','get_project_tree','search_code','read_code',
              'get_patents','get_certificates','search_experience','search_documents','query_skill_graph',
              'query_skill_evidence','find_related_skills','match_jd')


def run_tool(store, name, args, *, max_size=10000):
    if name not in TOOL_NAMES or not isinstance(args,dict):
        raise ValueError('工具未授权')
    query=str(args.get('query',''))[:1000]
    rid=str(args.get('id',''))[:100]
    if name=='get_profile': result=store.list(['profile'])
    elif name=='get_resume':
        archive=store.resume()
        result={'demo':archive['demo'],'records':[
            {'id':r['id'],'kind':r['kind'],'title':r['title'],
             **{k:r['data'][k] for k in ('start','end') if r['data'].get(k)}}
            for r in archive['records']],
            'notice':'完整已发布档案目录；详情使用项目、经历、专利或证书工具查询。'}
    elif name=='list_projects':
        result=[{'id':r['id'],'kind':r['kind'],'title':r['title'],'demo':r['demo'],
                 'summary':r['data'].get('summary',r['body'])[:350],
                 'data':{k:r['data'][k] for k in ('stack','organization','start','end','github_url','evidence_ids') if k in r['data']}}
                for r in store.list(['work_project','personal_project'])]
    elif name=='get_project_detail':
        result=store.get(rid)
        if result['kind'] not in ('work_project','personal_project'): raise ValueError('不是项目')
        result={'record':result,'evidence':store.evidence([e['id'] for e in store.evidence() if e['record_id']==rid])}
    elif name in ('get_patents','get_certificates'):
        result=store.list(['patent' if name=='get_patents' else 'certificate'])
    elif name in ('query_skill_graph','find_related_skills'):
        result=store.graph(rid or None,int(args.get('depth',2)))
    elif name=='query_skill_evidence':
        graph=store.graph(rid)
        result=store.evidence([e['evidence_id'] for e in graph['edges']])
    elif name in ('search_experience','search_documents'):
        kinds=('experience','work_project') if name=='search_experience' else ('source_document',)
        result=[r for r in store.search(query) if r['kind'] in kinds]
    elif name in ('read_code','search_code','get_project_tree'):
        records=[r for r in store.list(['source_document']) if r['data'].get('code')]
        if name=='get_project_tree':
            # Do not expose private repository metadata or unpublished filenames.
            result=[{'record_id':r['id'],'path':r['data']['path'],'commit_sha':r['data']['commit_sha']} for r in records if not rid or r['data'].get('repository_id')==rid]
        elif name=='read_code':
            path=str(args.get('path',''))
            if not safe_path(path): raise ValueError('代码路径不安全')
            found=[r for r in records if r['id']==rid and r['data']['path']==path]
            if not found: raise ValueError('代码不存在或未授权')
            r=found[0]; start=max(1,int(args.get('start',1))); end=min(start+79,int(args.get('end',start+39)))
            result={'record_id':rid,'path':path,'commit_sha':r['data']['commit_sha'],'start_line':start,'lines':r['body'].splitlines()[start-1:end]}
        else:
            # Exact literal search over bounded published snapshots, no Shell or regex execution.
            result=[]
            if query:
                for r in records:
                    for line,text in enumerate(r['body'].splitlines(),1):
                        if query.casefold() in text.casefold():
                            result.append({'record_id':r['id'],'path':r['data']['path'],'commit_sha':r['data']['commit_sha'],'line':line,'text':text[:400]})
                            if len(result)>=20: break
                    if len(result)>=20: break
    elif name=='match_jd':
        from .matching import mock_match
        result=mock_match(store,query)
    encoded=json.dumps(result,ensure_ascii=False)
    if len(encoded)>max_size:
        # Keep real JSON items intact: clipping serialized JSON used to hide IDs
        # and evidence behind an invalid fragment, provoking repeated tool calls.
        collection=next((key for key in ('records','nodes','details','evidence') if isinstance(result,dict) and isinstance(result.get(key),list)),None)
        items = result if isinstance(result,list) else result[collection] if collection else []
        bounded={'truncated':True,'notice':'结果超限；请按具体项目 ID 或关键词查询详情。','items':[], 'total':len(items)}
        if collection:bounded['item_type']=collection
        for item in items:
            candidate={**bounded,'items':bounded['items']+[item]}
            if len(json.dumps(candidate,ensure_ascii=False))>max_size:break
            bounded=candidate
        return bounded
    return result


def tool_schemas():
    descriptions={
        'get_profile':'获取姓名、职业简介和教育背景；一般自我介绍优先使用。',
        'get_resume':'获取完整已发布简历目录及记录 ID，非详细正文；不要反复读取目录。',
        'list_projects':'一次列出公司及个人项目、摘要、技术栈、真实 ID 和证据 ID；概述项目优先使用，不必逐个查询。',
        'get_project_detail':'读取一个项目的完整正文及证据；id 必须取自 list_projects，不能猜测项目名作为 ID。',
        'get_patents':'一次列出已公开专利及提案，包含状态；无需逐项重复查询。',
        'get_certificates':'一次列出已公开认证、获奖和语言资格。',
        'search_experience':'用 query 关键词检索任职及公司项目；不能读取私有原文。',
        'search_documents':'检索已公开源文档；空结果表示没有公开文档，不要反复查询。',
        'query_skill_graph':'查询已公开图谱，id 为节点 ID；未提供 id 时返回图谱概览。',
        'query_skill_evidence':'以图谱节点 ID 查询已公开证据。',
        'find_related_skills':'以图谱节点 ID 查询关联节点。',
        'get_project_tree':'读取已授权公开代码的文件目录；没有同步代码时返回空。',
        'search_code':'按 query 精确检索已授权公开代码；空结果不得推测实现。',
        'read_code':'用公开代码目录中的记录 id 和 path 读取有限行号；不能读服务器文件。',
        'match_jd':'用 query 对已公开材料执行明确标注的规则演示匹配。',
    }
    fields={'query':{'type':'string'},'id':{'type':'string'},'path':{'type':'string'},
            'start':{'type':'integer'},'end':{'type':'integer'},'depth':{'type':'integer'}}
    arguments={
        'get_profile':(), 'get_resume':(), 'list_projects':(), 'get_patents':(), 'get_certificates':(),
        'get_project_detail':('id',),'search_experience':('query',),'search_documents':('query',),
        'query_skill_graph':('id','depth'),'query_skill_evidence':('id',),'find_related_skills':('id','depth'),
        'get_project_tree':('id',),'search_code':('query',),'read_code':('id','path','start','end'),
        'match_jd':('query',),
    }
    required={name:keys for name,keys in arguments.items() if name in (
        'get_project_detail','search_experience','search_documents','query_skill_evidence','search_code','match_jd')}
    required.update(read_code=('id','path'),find_related_skills=('id',))
    return [{'type':'function','function':{'name':name,
             'description':'只读已公开资料。'+descriptions[name],
             'parameters':{'type':'object','properties':{key:fields[key] for key in arguments[name]},
                           'required':list(required.get(name,())), 'additionalProperties':False}}} for name in TOOL_NAMES]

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
    elif name=='get_resume': result=store.resume()
    elif name=='list_projects': result=store.list(['work_project','personal_project'])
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
        return {'truncated':True,'notice':'结果超限，请缩小查询范围','preview':encoded[:max_size]}
    return result


def tool_schemas():
    return [{'type':'function','function':{'name':name,'description':'只读已公开资料。未知信息不得推断。'+name,
             'parameters':{'type':'object','properties':{'query':{'type':'string'},'id':{'type':'string'},'path':{'type':'string'},'start':{'type':'integer'},'end':{'type':'integer'},'depth':{'type':'integer'}},'additionalProperties':False}}} for name in TOOL_NAMES]

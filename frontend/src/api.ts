import type { RecordItem } from './types'
const base = import.meta.env.VITE_API_BASE || ''
export async function api<T=any>(path:string, method:'GET'|'POST'|'PUT'|'DELETE'='GET', data?:unknown,registerCancel?:(cancel:()=>void)=>void):Promise<T> {
 return new Promise((resolve,reject)=> {const task=uni.request({
  url:base+'/api'+path,method,data:data as UniApp.RequestOptions['data'],withCredentials:true,
  header:{'Content-Type':'application/json',...(path.startsWith('/admin')?{'X-CareerTwin-Admin':'1'}:{}),...(uni.getStorageSync('ct_visitor')?{'X-Visitor-Token':uni.getStorageSync('ct_visitor')}:{})},
  success:(response)=>{ const body=response.data as any; if(response.statusCode>=400) reject(new Error(typeof body?.detail==='string'?body.detail:'请求失败，请检查输入及服务状态'));else {if(path==='/public/session'&&body.visitor_token)uni.setStorageSync('ct_visitor',body.visitor_token);resolve(body as T)} },
  fail:()=>reject(new Error('无法连接服务，请检查后端是否启动'))
 });registerCancel?.(()=>task.abort())})
}
export const publicRecords=(kind:string)=>api<RecordItem[]>('/public/'+kind)

export async function chatRequest(payload:Record<string,unknown>,onDelta:(text:string)=>void,registerCancel?:(cancel:()=>void)=>void):Promise<any>{
 // #ifdef H5
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),100000)
 try{
  registerCancel?.(()=>controller.abort())
  const response=await fetch(base+'/api/public/chat',{method:'POST',credentials:'include',signal:controller.signal,headers:{'Content-Type':'application/json','X-Visitor-Token':uni.getStorageSync('ct_visitor')||''},body:JSON.stringify({...payload,stream:true})})
  if(!response.ok){const error=await response.json();throw new Error(error.detail||'助手请求失败')}
  if(!response.body)throw new Error('浏览器不支持流式响应')
  const reader=response.body.getReader(),decoder=new TextDecoder();let buffer='',answer:any=null
  while(true){const {done,value}=await reader.read();buffer+=decoder.decode(value,{stream:!done});const blocks=buffer.split('\n\n');buffer=blocks.pop()||'';for(const block of blocks){const line=block.split('\n').find(l=>l.startsWith('data: '));if(!line)continue;const data=JSON.parse(line.slice(6));if(block.startsWith('event: done'))answer=data;else if(data.delta)onDelta(data.delta)}if(done)break}
  if(!answer)throw new Error('助手响应未完整结束，请重试')
  return answer
 }finally{clearTimeout(timer)}
 // #endif
 // #ifndef H5
 const answer=await api('/public/chat','POST',{...payload,stream:false},registerCancel);onDelta(answer.message);return answer
 // #endif
}

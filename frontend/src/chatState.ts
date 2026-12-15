import { ref } from 'vue'
import type { Evidence } from './types'

type Message = { role:string; text:string; evidence?:Evidence[]; mode?:string }
type Answer = { session_id:string; message:string; evidence?:Evidence[]; mode?:string }
type Request = (payload:Record<string,unknown>, onDelta:(text:string)=>void,
                registerCancel?:(cancel:()=>void)=>void)=>Promise<Answer>

export function createChatState(request:Request, getContext:()=>Record<string,string>) {
 const text=ref(''),session=ref<string|null>(null),busy=ref(false),error=ref('')
 const messages=ref<Message[]>([])
 let generation=0, cancelRequest:(()=>void)|undefined
 function invalidate() {
  generation++
  const cancel=cancelRequest
  cancelRequest=undefined
  // Cancellation is best effort; generation checks also protect uncancellable
  // transports and callbacks already queued before abort.
  try { cancel?.() } catch { /* A stopped transport must not prevent reset. */ }
 }
 function reset() {
  invalidate()
  messages.value=[];session.value=null;text.value='';error.value='';busy.value=false
 }
 async function send(question?:string) {
  const message=question||text.value.trim()
  if(!message||busy.value)return
  const current=++generation
  const active=()=>current===generation
  busy.value=true;error.value=''
  messages.value.push({role:'user',text:message},{role:'assistant',text:''})
  const reply=messages.value[messages.value.length-1]
  text.value=''
  try {
   const answer=await request({message,session_id:session.value,context:{...getContext()}},
    delta=>{if(active())reply.text+=delta},
    cancel=>{if(active())cancelRequest=cancel;else cancel()})
   if(!active())return
   session.value=answer.session_id
   Object.assign(reply,{text:answer.message,evidence:answer.evidence,mode:answer.mode})
  } catch(e) {
   if(active())error.value=e instanceof Error?e.message:'助手请求失败'
  } finally {
   if(active()){busy.value=false;cancelRequest=undefined}
  }
 }
 return {text,session,busy,error,messages,send,reset,dispose:invalidate}
}

export type ChatState = ReturnType<typeof createChatState>

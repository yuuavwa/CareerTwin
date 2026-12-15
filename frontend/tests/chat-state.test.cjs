const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const Module=require('node:module')
const ts=require('typescript')
function loadTs(file,transform=s=>s){
 const filename=path.resolve(__dirname,'../src',file)
 const js=ts.transpileModule(transform(fs.readFileSync(filename,'utf8')),
  {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText
 const loaded=new Module(filename,module);loaded.filename=filename;loaded.paths=module.paths
 loaded._compile(js,filename);return loaded.exports
}
const {createChatState}=loadTs('chatState.ts')
function deferredRequest(){
 const requests=[]
 const request=(payload,delta,registerCancel)=>new Promise((resolve,reject)=>{
  const call={payload,delta,resolve,reject,cancelled:false}
  requests.push(call);registerCancel?.(()=>{call.cancelled=true})
 })
 return {request,requests}
}
const answer=(id,text)=>({session_id:id,message:text,evidence:[],mode:'deepseek'})
test('new conversation cancels pending request and ignores late chunks/completion',async()=>{
 const fake=deferredRequest(),state=createChatState(fake.request,()=>({project_id:'project'}))
 const old=state.send('old question');fake.requests[0].delta('partial')
 state.text.value='unsent';state.error.value='previous error';state.reset()
 assert.equal(fake.requests[0].cancelled,true)
 assert.equal(state.busy.value,false);assert.equal(state.text.value,'');assert.equal(state.error.value,'')
 assert.doesNotThrow(()=>fake.requests[0].delta('late delta'))
 fake.requests[0].resolve(answer('old-session','late answer'));await old
 assert.deepEqual(state.messages.value,[]);assert.equal(state.session.value,null)
})
test('old completion cannot replace new messages/session or unlock a pending new request',async()=>{
 const fake=deferredRequest(),state=createChatState(fake.request,()=>({}))
 const old=state.send('old');state.reset();const current=state.send('new')
 fake.requests[1].delta('new partial');fake.requests[0].delta('old late')
 fake.requests[0].resolve(answer('old-session','old answer'));await old
 assert.equal(state.busy.value,true);assert.equal(state.session.value,null)
 assert.equal(state.messages.value[1].text,'new partial')
 assert.equal(fake.requests[1].payload.session_id,null)
 fake.requests[1].resolve(answer('new-session','new answer'));await current
 assert.equal(state.session.value,'new-session');assert.equal(state.messages.value[1].text,'new answer')
 assert.equal(state.busy.value,false)
})
test('late error after reset cannot alter new conversation error or loading state',async()=>{
 const fake=deferredRequest(),state=createChatState(fake.request,()=>({}))
 const old=state.send('old');state.reset();const current=state.send('new')
 fake.requests[0].reject(new Error('old request failed'));await old
 assert.equal(state.error.value,'');assert.equal(state.busy.value,true)
 fake.requests[1].reject(new Error('current failure'));await current
 assert.equal(state.error.value,'current failure');assert.equal(state.busy.value,false)
})
test('unmount invalidates pending callbacks and aborts the transport',async()=>{
 const fake=deferredRequest(),state=createChatState(fake.request,()=>({}))
 const pending=state.send('question');state.dispose()
 assert.equal(fake.requests[0].cancelled,true)
 fake.requests[0].delta('late');fake.requests[0].resolve(answer('late','ignored'));await pending
 assert.equal(state.messages.value[1].text,'');assert.equal(state.session.value,null)
})
function platform(source,target){
 let include=true
 return source.replaceAll('import.meta.env.VITE_API_BASE',"''").split('\n').filter(line=>{
  if(line.includes('// #ifdef H5')){include=target==='h5';return false}
  if(line.includes('// #ifndef H5')){include=target!=='h5';return false}
  if(line.includes('// #endif')){include=true;return false}
  return include
 }).join('\n')
}
test('H5 transport cancellation aborts fetch and settles the request',async()=>{
 const previousFetch=global.fetch,previousUni=global.uni
 global.uni={getStorageSync:()=>''}
 let signal
 global.fetch=async(url,options)=>new Promise((resolve,reject)=>{
  signal=options.signal;signal.addEventListener('abort',()=>reject(new Error('cancelled')),{once:true})
 })
 try{
  const {chatRequest}=loadTs('api.ts',source=>platform(source,'h5'))
  let cancel;const pending=chatRequest({message:'question'},()=>{},fn=>{cancel=fn})
  const rejection=assert.rejects(pending,/cancelled/);cancel();await rejection
  assert.equal(signal.aborted,true)
 }finally{global.fetch=previousFetch;global.uni=previousUni}
})
test('mini program transport cancellation invokes requestTask.abort',async()=>{
 const previousUni=global.uni;let aborted=false
 global.uni={getStorageSync:()=>'',request:options=>({abort(){aborted=true;options.fail()}})}
 try{
  const {chatRequest}=loadTs('api.ts',source=>platform(source,'mini'))
  let cancel;const pending=chatRequest({message:'question'},()=>{},fn=>{cancel=fn})
  const rejection=assert.rejects(pending);cancel();await rejection;assert.equal(aborted,true)
 }finally{global.uni=previousUni}
})

function mountChat(state){
 const vue=require('vue'),compiler=require('@vue/compiler-sfc')
 const filename=path.resolve(__dirname,'../src/components/ChatView.vue')
 const {descriptor}=compiler.parse(fs.readFileSync(filename,'utf8'),{filename})
 const script=compiler.compileScript(descriptor,{id:'chat-regression',inlineTemplate:true,
  templateOptions:{compilerOptions:{isCustomElement:()=>true}}})
 const js=ts.transpileModule(script.content,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText
 const loaded=new Module(filename,module);loaded.filename=filename;loaded.paths=module.paths;loaded._compile(js,filename)
 const make=type=>({type,tagName:type.toUpperCase(),children:[],props:{},text:'',parent:null,addEventListener(){},removeEventListener(){}})
 const renderer=vue.createRenderer({
  createElement:make,createText:text=>({...make('#text'),text}),createComment:text=>({...make('#comment'),text}),
  insert(node,parent,anchor){if(node.parent){const previous=node.parent.children;previous.splice(previous.indexOf(node),1)}node.parent=parent;const i=anchor?parent.children.indexOf(anchor):-1;if(i<0)parent.children.push(node);else parent.children.splice(i,0,node)},
  remove(node){if(node.parent){const siblings=node.parent.children;siblings.splice(siblings.indexOf(node),1);node.parent=null}},
  setText(node,text){node.text=text},setElementText(node,text){node.text=text;node.children=[]},
  parentNode:node=>node.parent,nextSibling:node=>node.parent?.children[node.parent.children.indexOf(node)+1]||null,
  patchProp(node,key,oldValue,value){node.props[key]=value},
 })
 const visible=vue.ref(true),root=make('root')
 const app=renderer.createApp({setup(){vue.onBeforeUnmount(state.dispose);return()=>visible.value?vue.h(loaded.exports.default,{context:{},chat:state}):vue.h('view')}})
 app.mount(root)
 const all=node=>[node,...node.children.flatMap(all)]
 const contents=node=>node.text+node.children.map(contents).join('')
 return {visible,root,app,all,contents,tick:vue.nextTick}
}
test('actual new-conversation button resets safely during a pending response',async()=>{
 const fake=deferredRequest(),state=createChatState(fake.request,()=>({})),view=mountChat(state)
 try{
  const old=state.send('old question');await view.tick()
  const button=view.all(view.root).find(node=>node.type==='button'&&view.contents(node)==='新对话')
  assert.ok(button);button.props.onClick()
  assert.equal(fake.requests[0].cancelled,true)
  assert.doesNotThrow(()=>fake.requests[0].delta('late delta'))
  fake.requests[0].resolve(answer('old','late answer'));await old;await view.tick()
  assert.equal(state.messages.value.length,0);assert.equal(state.error.value,'')
  assert.ok(!view.contents(view.root).includes('late answer'))
 }finally{view.app.unmount()}
})
test('unmounting and remounting assistant tab preserves pending reply and session',async()=>{
 const fake=deferredRequest(),state=createChatState(fake.request,()=>({})),view=mountChat(state)
 try{
  const pending=state.send('keep this question');await view.tick()
  view.visible.value=false;await view.tick()
  assert.equal(fake.requests[0].cancelled,false)
  fake.requests[0].delta('background partial')
  fake.requests[0].resolve(answer('retained-session','answer received while on another tab'));await pending
  view.visible.value=true;await view.tick()
  assert.ok(view.contents(view.root).includes('keep this question'))
  assert.ok(view.contents(view.root).includes('answer received while on another tab'))
  assert.equal(state.session.value,'retained-session')
  const followup=state.send('follow-up')
  assert.equal(fake.requests[1].payload.session_id,'retained-session')
  fake.requests[1].resolve(answer('retained-session','follow-up answer'));await followup
 }finally{view.app.unmount()}
})
